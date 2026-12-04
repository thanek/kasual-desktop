import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';

const SAMPLING_SLACK_PX = 8;
const BLUR_REACH = 2;

const LENS_DECLARATIONS = `
uniform float target_width;
uniform float target_height;
uniform float pane_width;
uniform float pane_height;
uniform float corner_radius;
uniform float refraction;
uniform float bevel;
uniform float dispersion;
uniform float saturation;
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
float bend = rim * rim * refraction;
vec2 seen = p + normal * bend;
vec2 spread = normal * dispersion * rim;
vec2 low = sample_min + 0.5;
vec2 high = sample_max - 0.5;

vec3 colour = vec3(
    texture2D(cogl_sampler0, (clamp(seen - spread, low, high) + margin) / target).r,
    texture2D(cogl_sampler0, (clamp(seen, low, high) + margin) / target).g,
    texture2D(cogl_sampler0, (clamp(seen + spread, low, high) + margin) / target).b);
float grey = dot(colour, vec3(0.2126, 0.7152, 0.0722));
colour = mix(vec3(grey), colour, saturation);

cogl_color_out = vec4(colour, 1.0) * coverage;
`;

const GlassLens = GObject.registerClass(
class GlassLens extends Clutter.ShaderEffect {
    constructor(width, height, radius, look, onScreen) {
        super();
        this._target = [0, 0];
        this.set_uniform_float('sample_min', 2, [onScreen.minX, onScreen.minY]);
        this.set_uniform_float('sample_max', 2, [onScreen.maxX, onScreen.maxY]);
        this.set_uniform_float('pane_width', 1, [width]);
        this.set_uniform_float('pane_height', 1, [height]);
        this.set_uniform_float('corner_radius', 1, [radius]);
        this.set_uniform_float('refraction', 1, [look.refraction]);
        this.set_uniform_float('bevel', 1, [Math.max(look.bevel, 1)]);
        this.set_uniform_float('dispersion', 1, [look.dispersion]);
        this.set_uniform_float('saturation', 1, [look.saturation]);
    }

    vfunc_get_static_snippet() {
        return Cogl.Snippet.new(Cogl.SnippetHook.FRAGMENT, LENS_DECLARATIONS, LENS_CODE);
    }

    vfunc_paint_target(node, paintContext) {
        const [, width, height] = this.get_target_size();
        if (width !== this._target[0] || height !== this._target[1]) {
            this._target = [width, height];
            this.set_uniform_float('target_width', 1, [width]);
            this.set_uniform_float('target_height', 1, [height]);
        }
        super.vfunc_paint_target(node, paintContext);
    }
});

function samplingMargin(look) {
    return Math.ceil(look.blur + look.refraction + look.dispersion) + SAMPLING_SLACK_PX;
}

function windowsBelow(actor) {
    const siblings = global.window_group.get_children();
    return siblings.slice(0, siblings.indexOf(actor)).filter(a => a.visible);
}

function frameOffset(win) {
    const frame = win.get_frame_rect();
    const buffer = win.get_buffer_rect();
    return {x: frame.x - buffer.x, y: frame.y - buffer.y};
}

function screenAround(win, left, top, inset) {
    const monitor = global.display.get_monitor_geometry(win.get_monitor());
    return {
        minX: monitor.x - left + inset, minY: monitor.y - top + inset,
        maxX: monitor.x + monitor.width - left - inset,
        maxY: monitor.y + monitor.height - top - inset,
    };
}

function paneActor({x, y, w, h, r}, look, win, actor, offset) {
    const margin = samplingMargin(look);
    const onScreen = screenAround(win, actor.x + x + offset.x, actor.y + y + offset.y,
        BLUR_REACH * look.blur);
    const pane = new Clutter.Actor({
        x: x + offset.x - margin, y: y + offset.y - margin,
        width: w + 2 * margin, height: h + 2 * margin,
        reactive: false, clip_to_allocation: true,
    });
    for (const source of windowsBelow(actor)) {
        pane.add_child(new Clutter.Clone({
            source,
            x: source.x - actor.x - pane.x,
            y: source.y - actor.y - pane.y,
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
    constructor(win, glass) {
        this._win = win;
        this._actor = win.get_compositor_private();
        this._glass = glass;
        this._panes = [];
        this._restackedId = global.display.connect('restacked', () => this._rebuild());
        this._actorDestroyId = this._actor.connect('destroy', () => this._outlivedByPanes());
        this._rebuild();
    }

    _outlivedByPanes() {
        global.display.disconnect(this._restackedId);
        this._restackedId = 0;
        this._actorDestroyId = 0;
        this._actor = null;
        this._panes = [];
    }

    cover(glass) {
        this._glass = glass;
        this._rebuild();
    }

    _rebuild() {
        if (!this._actor)
            return;
        this._removePanes();
        const offset = frameOffset(this._win);
        for (const spec of this._glass.panes) {
            const pane = paneActor(spec, this._glass.look, this._win, this._actor, offset);
            this._actor.insert_child_at_index(pane, this._panes.length);
            this._panes.push(pane);
        }
    }

    _removePanes() {
        for (const pane of this._panes)
            pane.destroy();
        this._panes = [];
    }

    destroy() {
        if (!this._actor)
            return;
        global.display.disconnect(this._restackedId);
        this._actor.disconnect(this._actorDestroyId);
        this._removePanes();
    }
}

export class BackdropGlass {
    constructor(isOurs) {
        this._isOurs = isOurs;
        this._wanted = new Map();
        this._glassed = new Map();
        this._windowSignals = new Map();
        this._windowCreatedId = global.display.connect(
            'window-created', (_display, win) => this._coverOnceShown(win));
    }

    cover(title, glass) {
        if (glass.panes.length === 0)
            this._wanted.delete(title);
        else
            this._wanted.set(title, glass);
        const win = this._newestWindowTitled(title);
        if (win)
            this._apply(win);
    }

    destroy() {
        global.display.disconnect(this._windowCreatedId);
        for (const [win, ids] of this._windowSignals)
            ids.forEach(id => win.disconnect(id));
        this._windowSignals.clear();
        for (const glassed of this._glassed.values())
            glassed.destroy();
        this._glassed.clear();
        this._wanted.clear();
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
        } else if (glassed) {
            glassed.cover(glass);
        } else if (win.get_compositor_private()) {
            this._glassed.set(win, new GlassedWindow(win, glass));
            if (!this._windowSignals.has(win))
                this._windowSignals.set(win, [win.connect('unmanaged', () => this._forget(win))]);
        }
    }

    _forget(win) {
        this._glassed.get(win)?.destroy();
        this._glassed.delete(win);
        for (const id of this._windowSignals.get(win) ?? [])
            win.disconnect(id);
        this._windowSignals.delete(win);
    }
}
