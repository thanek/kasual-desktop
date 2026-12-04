import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const TAG = '[kasual-glass-spike]';
const BUS_NAME = 'org.consoledesktop.GlassSpike';
const OBJECT_PATH = '/org/consoledesktop/GlassSpike';

const IFACE = `
<node>
  <interface name="org.consoledesktop.GlassSpike">
    <method name="SetGlass">
      <arg type="s" direction="in" name="title"/>
      <arg type="s" direction="in" name="panesJson"/>
      <arg type="s" direction="out" name="result"/>
    </method>
  </interface>
</node>`;

const SAMPLING_SLACK_PX = 8;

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
vec2 lens = (p + margin + normal * bend) / target;
vec2 spread = normal * dispersion * rim / target;

vec3 colour = vec3(
    texture2D(cogl_sampler0, lens - spread).r,
    texture2D(cogl_sampler0, lens).g,
    texture2D(cogl_sampler0, lens + spread).b);
float grey = dot(colour, vec3(0.2126, 0.7152, 0.0722));
colour = mix(vec3(grey), colour, saturation);

cogl_color_out = vec4(colour, 1.0) * coverage;
`;

const GlassLens = GObject.registerClass(
class GlassLens extends Clutter.ShaderEffect {
    constructor(width, height, radius, look) {
        super();
        this._target = [0, 0];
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

function underlays(actor) {
    const siblings = global.window_group.get_children();
    return siblings.slice(0, siblings.indexOf(actor)).filter(a => a.visible);
}

function samplingMargin(look) {
    return Math.ceil(look.blur + look.refraction + look.dispersion) + SAMPLING_SLACK_PX;
}

function paneActor({x, y, w, h, r}, look, actor, offset) {
    const margin = samplingMargin(look);
    const pane = new Clutter.Actor({
        x: x + offset.x - margin, y: y + offset.y - margin,
        width: w + 2 * margin, height: h + 2 * margin,
        reactive: false, clip_to_allocation: true,
    });
    for (const source of underlays(actor)) {
        pane.add_child(new Clutter.Clone({
            source,
            x: source.x - actor.x - pane.x,
            y: source.y - actor.y - pane.y,
        }));
    }
    pane.add_effect_with_name('lens', new GlassLens(w, h, r ?? 0, look));
    if (look.blur > 0) {
        pane.add_effect_with_name('blur', new Shell.BlurEffect({
            mode: Shell.BlurMode.ACTOR, radius: look.blur, brightness: 1.0,
        }));
    }
    return pane;
}

function frameOffset(win) {
    const frame = win.get_frame_rect();
    const buffer = win.get_buffer_rect();
    return {x: frame.x - buffer.x, y: frame.y - buffer.y};
}

class GlassedWindow {
    constructor(win) {
        this._win = win;
        this._actor = win.get_compositor_private();
        this._specs = [];
        this._look = null;
        this._panes = [];
        this._restackedId = global.display.connect('restacked', () => this._rebuild());
    }

    show(specs, look) {
        this._specs = specs;
        this._look = look;
        this._rebuild();
    }

    _rebuild() {
        this._removePanes();
        const offset = frameOffset(this._win);
        for (const spec of this._specs) {
            const pane = paneActor(spec, this._look, this._actor, offset);
            this._actor.insert_child_at_index(pane, this._panes.length);
            this._panes.push(pane);
        }
    }

    _removePanes() {
        for (const pane of this._panes)
            pane.destroy();
        this._panes = [];
    }

    clear() {
        global.display.disconnect(this._restackedId);
        this._removePanes();
    }
}

class GlassService {
    constructor() {
        this._glassed = new Map();
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, OBJECT_PATH);
        this._nameId = Gio.bus_own_name_on_connection(
            Gio.DBus.session, BUS_NAME, Gio.BusNameOwnerFlags.REPLACE, null, null);
    }

    destroy() {
        Gio.bus_unown_name(this._nameId);
        this._dbus.unexport();
        for (const glassed of this._glassed.values())
            glassed.clear();
        this._glassed.clear();
    }

    SetGlass(title, panesJson) {
        const win = global.get_window_actors()
            .map(a => a.meta_window)
            .find(w => w.get_title() === title);
        if (!win)
            return `no window titled "${title}"`;
        const {panes, look} = JSON.parse(panesJson);
        let glassed = this._glassed.get(win);
        if (!glassed) {
            glassed = new GlassedWindow(win);
            this._glassed.set(win, glassed);
            win.connect('unmanaged', () => {
                glassed.clear();
                this._glassed.delete(win);
            });
        }
        glassed.show(panes, look);
        console.log(`${TAG} ${panes.length} panes on "${title}" ${JSON.stringify(look)}`);
        return `ok ${panes.length}`;
    }
}

export default class GlassSpikeExtension extends Extension {
    enable() {
        this._service = new GlassService();
    }

    disable() {
        this._service.destroy();
        this._service = null;
    }
}
