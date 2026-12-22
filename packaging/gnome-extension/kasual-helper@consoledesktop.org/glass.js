import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

const SAMPLING_SLACK_PX = 8;
const BLUR_REACH = 2;
const CLIPPED_REDRAWS_OFF = Clutter.DrawDebugFlag.DISABLE_CLIPPED_REDRAWS;

const LENS_DECLARATIONS = `
#define EDGE_WIDTH_PX 2.5
#define GLASS_INDEX 1.5
#define EDGE_DEVIATION 0.84107
uniform float target_width;
uniform float target_height;
uniform float pane_width;
uniform float pane_height;
uniform float corner_radius;
uniform float refraction;
uniform float bevel;
uniform float dispersion;
uniform float saturation;
uniform float highlight;
uniform float highlight_saturation;
uniform vec2 sample_min;
uniform vec2 sample_max;
`;

const LENS_CODE = `
vec2 target = vec2(target_width, target_height);
vec2 size = vec2(pane_width, pane_height);
vec2 margin = (target - size) * 0.5;
vec2 p = cogl_tex_coord_in[0].xy * target - margin;

vec2 centred = p - size * 0.5;
vec2 corner = abs(centred) - (size * 0.5 - vec2(corner_radius));
float distance_out = length(max(corner, 0.0)) + min(max(corner.x, corner.y), 0.0) - corner_radius;
float coverage = clamp(0.5 - distance_out, 0.0, 1.0);

vec2 outward = max(corner, 0.0);
if (outward.x <= 0.0 && outward.y <= 0.0)
    outward = corner.x > corner.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
vec2 normal = normalize(outward) * sign(centred);

float rim = clamp(1.0 + distance_out / bevel, 0.0, 1.0);
float slope = rim * rim * rim * pow(max(1.0 - pow(rim, 4.0), 1e-4), -0.75);
float tilt = atan(slope);
float deviation = tilt - asin(sin(tilt) / GLASS_INDEX);
float bend = refraction * deviation / EDGE_DEVIATION;
vec2 seen = p + normal * bend;
vec2 spread = normal * dispersion * deviation / EDGE_DEVIATION;
vec2 low = sample_min + 0.5;
vec2 high = sample_max - 0.5;

vec3 colour = vec3(
    texture2D(cogl_sampler0, (clamp(seen - spread, low, high) + margin) / target).r,
    texture2D(cogl_sampler0, (clamp(seen, low, high) + margin) / target).g,
    texture2D(cogl_sampler0, (clamp(seen + spread, low, high) + margin) / target).b);
float grey = dot(colour, vec3(0.2126, 0.7152, 0.0722));
colour = mix(vec3(grey), colour, saturation);

vec2 towards_light = normalize(vec2(-0.6, -0.8));
float facing = dot(normal, towards_light);
float edge = clamp(1.0 + distance_out / EDGE_WIDTH_PX, 0.0, 1.0);
float sheen = edge * (0.6 + 0.4 * max(facing, 0.0));
vec3 lit = colour + highlight * sheen;
vec3 vivid = vec3(dot(lit, vec3(0.2126, 0.7152, 0.0722)));
vivid += (lit - vivid) * highlight_saturation;
colour = clamp(mix(lit, vivid, sheen), 0.0, 1.0);

cogl_color_out = vec4(colour, 1.0) * coverage;
`;

function snippetLens() {
    return GObject.registerClass(
    class SnippetLens extends Clutter.ShaderEffect {
        vfunc_get_static_snippet() {
            return Cogl.Snippet.new(Cogl.SnippetHook.FRAGMENT, LENS_DECLARATIONS, LENS_CODE);
        }

        setUniform(name, components, values) {
            this.set_uniform_float(name, components, values);
        }
    });
}

function pipelineLens() {
    return GObject.registerClass(
    class PipelineLens extends Shell.GLSLEffect {
        vfunc_build_pipeline() {
            this.add_glsl_snippet(Cogl.SnippetHook.FRAGMENT, LENS_DECLARATIONS, LENS_CODE, false);
        }

        setUniform(name, components, values) {
            this.set_uniform_float(this.get_uniform_location(name), components, values);
        }
    });
}

const LensFoundation = Shell.GLSLEffect ? pipelineLens() : snippetLens();

const GlassLens = GObject.registerClass(
class GlassLens extends LensFoundation {
    constructor(width, height, radius, look, onScreen) {
        super();
        this._target = [0, 0];
        this.setUniform('sample_min', 2, [onScreen.minX, onScreen.minY]);
        this.setUniform('sample_max', 2, [onScreen.maxX, onScreen.maxY]);
        this.setUniform('pane_width', 1, [width]);
        this.setUniform('pane_height', 1, [height]);
        this.setUniform('corner_radius', 1, [radius]);
        this.setUniform('refraction', 1, [look.refraction]);
        this.setUniform('bevel', 1, [Math.max(look.bevel, 1)]);
        this.setUniform('dispersion', 1, [look.dispersion]);
        this.setUniform('saturation', 1, [look.saturation]);
        this.setUniform('highlight', 1, [look.highlight]);
        this.setUniform('highlight_saturation', 1, [look.highlight_saturation ?? 1]);
    }

    vfunc_paint_target(node, paintContext) {
        const [, width, height] = this.get_target_size();
        if (width !== this._target[0] || height !== this._target[1]) {
            this._target = [width, height];
            this.setUniform('target_width', 1, [width]);
            this.setUniform('target_height', 1, [height]);
        }
        super.vfunc_paint_target(node, paintContext);
    }
});

function samplingMargin(look) {
    return Math.ceil(look.blur + look.refraction + look.dispersion) + SAMPLING_SLACK_PX;
}

function windowStack() {
    return [...global.window_group.get_children(), ...global.top_window_group.get_children()];
}

function windowsBelow(actor) {
    const stack = windowStack();
    return stack.slice(0, stack.indexOf(actor)).filter(a => a.visible);
}

function frameOffset(win) {
    const frame = win.get_frame_rect();
    const buffer = win.get_buffer_rect();
    return {x: frame.x - buffer.x, y: frame.y - buffer.y};
}

function screenAround(win, left, top, inset) {
    const where = global.display.get_monitor_index_for_rect(win.get_frame_rect());
    const monitor = global.display.get_monitor_geometry(where);
    return {
        minX: monitor.x - left + inset, minY: monitor.y - top + inset,
        maxX: monitor.x + monitor.width - left - inset,
        maxY: monitor.y + monitor.height - top - inset,
    };
}

function placeOf(windowActor) {
    const buffer = windowActor.meta_window?.get_buffer_rect();
    return buffer ? {x: buffer.x, y: buffer.y} : {x: windowActor.x, y: windowActor.y};
}

function paneActor({x, y, w, h, r}, look, win, actor, offset, sources) {
    const margin = samplingMargin(look);
    const origin = placeOf(actor);
    const onScreen = screenAround(win, origin.x + x + offset.x, origin.y + y + offset.y,
        BLUR_REACH * look.blur);
    const pane = new Clutter.Actor({
        x: x + offset.x - margin, y: y + offset.y - margin,
        width: w + 2 * margin, height: h + 2 * margin,
        reactive: false, clip_to_allocation: true,
    });
    for (const source of sources) {
        const place = placeOf(source);
        pane.add_child(new Clutter.Clone({
            source,
            x: place.x - origin.x - pane.x,
            y: place.y - origin.y - pane.y,
        }));
    }
    pane.add_effect_with_name('lens', new GlassLens(w, h, r, look, onScreen));
    if (look.blur > 0) {
        pane.add_effect_with_name('blur', new Shell.BlurEffect({
            mode: Shell.BlurMode.ACTOR, radius: look.blur, brightness: 1.0,
        }));
    }
    return pane;
}

class GlassedWindow {
    constructor(win, glass, onShownChanged) {
        this._win = win;
        this._actor = win.get_compositor_private();
        this._glass = glass;
        this._onShownChanged = onShownChanged;
        this._panes = [];
        this._sources = new Map();
        this._rebuildLater = 0;
        this._restackedId = global.display.connect('restacked', () => this._rebuild());
        this._movedIds = ['position-changed', 'size-changed'].map(
            signal => win.connect(signal, () => this._rebuild()));
        this._actorDestroyId = this._actor.connect('destroy', () => this._outlivedByPanes());
        this._mappedId = this._actor.connect('notify::mapped', () => this._onShownChanged());
        this._rebuild();
    }

    get shown() {
        return !!this._actor?.mapped && this._panes.length > 0;
    }

    _outlivedByPanes() {
        global.display.disconnect(this._restackedId);
        this._restackedId = 0;
        this._forgetMoves();
        this._forgetSources();
        this._cancelRebuild();
        this._actorDestroyId = 0;
        this._mappedId = 0;
        this._actor = null;
        this._panes = [];
        this._onShownChanged();
    }

    describe() {
        const box = actor => [actor.x, actor.y, actor.width, actor.height];
        const frame = this._win.get_frame_rect();
        const buffer = this._win.get_buffer_rect();
        return {
            title: this._win.get_title(),
            monitor: this._win.get_monitor(),
            frame: [frame.x, frame.y, frame.width, frame.height],
            buffer: [buffer.x, buffer.y, buffer.width, buffer.height],
            actor: this._actor ? box(this._actor) : null,
            mapped: !!this._actor?.mapped,
            depth: this._actor ? windowStack().indexOf(this._actor) : -1,
            panes: this._panes.map(pane => ({
                box: box(pane),
                mapped: pane.mapped,
                clones: pane.get_children().map(clone => ({
                    source: clone.source?.meta_window?.get_title?.() ?? String(clone.source),
                    box: box(clone),
                    sourceMapped: !!clone.source?.mapped,
                    sourceVisible: !!clone.source?.visible,
                })),
            })),
        };
    }

    _forgetMoves() {
        this._movedIds.forEach(id => this._win.disconnect(id));
        this._movedIds = [];
    }

    cover(glass) {
        this._glass = glass;
        this._rebuild();
    }

    _rebuild() {
        if (!this._actor)
            return;
        this._removePanes();
        const sources = windowsBelow(this._actor);
        const offset = frameOffset(this._win);
        for (const spec of this._glass.panes) {
            const pane = paneActor(spec, this._glass.look, this._win, this._actor, offset, sources);
            this._actor.insert_child_at_index(pane, this._panes.length);
            this._panes.push(pane);
        }
        sources.forEach(source => this._watch(source));
        this._onShownChanged();
    }

    _watch(source) {
        const win = source.meta_window;
        const onChange = () => this._rebuildSoon();
        const links = [[source, source.connect('notify::visible', onChange)]];
        if (win) {
            for (const signal of ['position-changed', 'size-changed'])
                links.push([win, win.connect(signal, onChange)]);
        }
        links.push([source, source.connect('destroy', () => {
            this._unwatch(source);
            this._rebuildSoon();
        })]);
        this._sources.set(source, links);
    }

    _unwatch(source) {
        this._sources.get(source)?.forEach(([emitter, id]) => emitter.disconnect(id));
        this._sources.delete(source);
    }

    _forgetSources() {
        [...this._sources.keys()].forEach(source => this._unwatch(source));
    }

    _rebuildSoon() {
        if (this._rebuildLater)
            return;
        this._rebuildLater = global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
            this._rebuildLater = 0;
            this._rebuild();
            return false;
        });
    }

    _cancelRebuild() {
        if (this._rebuildLater)
            global.compositor.get_laters().remove(this._rebuildLater);
        this._rebuildLater = 0;
    }

    _removePanes() {
        this._forgetSources();
        for (const pane of this._panes)
            pane.destroy();
        this._panes = [];
    }

    destroy() {
        if (!this._actor)
            return;
        global.display.disconnect(this._restackedId);
        this._forgetMoves();
        this._cancelRebuild();
        this._actor.disconnect(this._actorDestroyId);
        this._actor.disconnect(this._mappedId);
        this._removePanes();
    }
}

// An offscreen effect painted for a clipped part of the stage keeps nothing beyond
// the clip, so while a pane is on screen every frame redraws the whole stage.
class WholeFrames {
    constructor() {
        this._forced = false;
    }

    want(whole) {
        if (whole === this._forced)
            return;
        const [, drawFlags] = Clutter.get_debug_flags();
        if (whole && !(drawFlags & CLIPPED_REDRAWS_OFF)) {
            Clutter.add_debug_flags(0, CLIPPED_REDRAWS_OFF, 0);
            this._forced = true;
        } else if (!whole) {
            Clutter.remove_debug_flags(0, CLIPPED_REDRAWS_OFF, 0);
            this._forced = false;
        }
    }
}

export class BackdropGlass {
    constructor(isOurs) {
        this._isOurs = isOurs;
        this._wholeFrames = new WholeFrames();
        this._wanted = new Map();
        this._glassed = new Map();
        this._windowSignals = new Map();
        this._client = null;
        this._clientWatchId = 0;
        this._windowCreatedId = global.display.connect(
            'window-created', (_display, win) => this._coverOnceShown(win));
    }

    cover(title, glass, client) {
        this._serve(client);
        if (glass.panes.length === 0)
            this._wanted.delete(title);
        else
            this._wanted.set(title, glass);
        const win = this._newestWindowTitled(title);
        if (win)
            this._apply(win);
    }

    destroy() {
        this._unwatchClient();
        global.display.disconnect(this._windowCreatedId);
        for (const [win, ids] of this._windowSignals)
            ids.forEach(id => win.disconnect(id));
        this._windowSignals.clear();
        for (const glassed of this._glassed.values())
            glassed.destroy();
        this._glassed.clear();
        this._wanted.clear();
        this._wholeFrames.want(false);
    }

    _serve(client) {
        if (client === this._client)
            return;
        this._release();
        this._client = client;
        this._clientWatchId = Gio.bus_watch_name_on_connection(
            Gio.DBus.session, client, Gio.BusNameWatcherFlags.NONE, null, () => this._release());
    }

    _release() {
        this._unwatchClient();
        this._wanted.clear();
        for (const win of [...this._glassed.keys()])
            this._apply(win);
    }

    _unwatchClient() {
        if (this._clientWatchId)
            Gio.bus_unwatch_name(this._clientWatchId);
        this._clientWatchId = 0;
        this._client = null;
    }

    _newestWindowTitled(title) {
        return global.get_window_actors()
            .map(actor => actor.meta_window)
            .filter(win => win && this._isOurs(win) && win.get_title() === title)
            .sort((a, b) => b.get_stable_sequence() - a.get_stable_sequence())[0];
    }

    _coverOnceShown(win) {
        const ids = [
            win.connect('shown', () => {
                if (this._newestWindowTitled(win.get_title()) === win)
                    this._apply(win);
            }),
            win.connect('unmanaged', () => this._forget(win)),
        ];
        this._windowSignals.set(win, ids);
    }

    _apply(win) {
        const glass = this._isOurs(win) ? this._wanted.get(win.get_title()) : undefined;
        const glassed = this._glassed.get(win);
        if (!glass) {
            glassed?.destroy();
            this._glassed.delete(win);
            this._syncWholeFrames();
        } else if (glassed) {
            glassed.cover(glass);
        } else if (win.get_compositor_private()) {
            this._glassed.set(win, new GlassedWindow(win, glass, () => this._syncWholeFrames()));
            this._syncWholeFrames();
            if (!this._windowSignals.has(win))
                this._windowSignals.set(win, [win.connect('unmanaged', () => this._forget(win))]);
        }
    }

    describe() {
        return {
            wholeFrames: this._wholeFrames._forced,
            wanted: [...this._wanted.keys()],
            windows: [...this._glassed.values()].map(glassed => glassed.describe()),
        };
    }

    _syncWholeFrames() {
        this._wholeFrames.want([...this._glassed.values()].some(glassed => glassed.shown));
    }

    _forget(win) {
        this._glassed.get(win)?.destroy();
        this._glassed.delete(win);
        this._syncWholeFrames();
        for (const id of this._windowSignals.get(win) ?? [])
            win.disconnect(id);
        this._windowSignals.delete(win);
    }
}
