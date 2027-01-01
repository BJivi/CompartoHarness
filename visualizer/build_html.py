#!/usr/bin/env python3
"""Build a deterministic, self-contained SVG circuit diagram."""

import argparse
import html
import json
from pathlib import Path


WIDTH = 1080
CARD_W = 250
CARD_H = 150
X_BY_ROLE = {"source": 30, "adapter": 320, "gate": 610, "sink": 800}


def safe_manifest_text(data):
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False).replace("<", "\\u003c")


def node_positions(nodes):
    positions = {}
    counts = {}
    for node in nodes:
        role = node.get("role", "gate")
        x = X_BY_ROLE.get(role, 610)
        row = counts.get(role, 0)
        counts[role] = row + 1
        positions[node.get("id", "")]= (x, 30 + row * 190)
    return positions


def port_y(node, direction, port_name, y):
    ports = node.get(direction, [])
    names = [port.get("name", "") for port in ports]
    index = names.index(port_name) if port_name in names else 0
    return y + 86 + index * 15


def wire_svg(edge, nodes, positions):
    by_id = {node.get("id"): node for node in nodes}
    source = by_id.get(edge.get("from_node"), {})
    target = by_id.get(edge.get("to_node"), {})
    sx, sy = positions.get(edge.get("from_node"), (0, 0))
    tx, ty = positions.get(edge.get("to_node"), (0, 0))
    start_x = sx + CARD_W
    start_y = port_y(source, "outputs", edge.get("from_port", ""), sy)
    end_x = tx
    end_y = port_y(target, "inputs", edge.get("to_port", ""), ty)
    middle = (start_x + end_x) // 2
    label = html.escape(str(edge.get("data_type", "")))
    edge_key = html.escape(f"{edge.get('from_node')}:{edge.get('from_port')}:{edge.get('to_node')}:{edge.get('to_port')}", quote=True)
    return f'<g class="wire" data-source="{html.escape(str(edge.get("from_node", "")))}" data-target="{html.escape(str(edge.get("to_node", "")))}" data-wire="{edge_key}"><path d="M {start_x} {start_y} C {middle} {start_y}, {middle} {end_y}, {end_x} {end_y}" marker-end="url(#arrow)"/><text x="{middle}" y="{(start_y + end_y) // 2 - 5}">{label}</text></g>'


def badge_class(value, limit):
    return "bad" if value > limit else "good"


def node_svg(node, position, limits):
    x, y = position
    cc = int(node.get("cc", 1))
    nesting = int(node.get("max_nesting", 0))
    title = html.escape(str(node.get("name", node.get("id", "node"))))
    node_id = html.escape(str(node.get("id", "")), quote=True)
    role = html.escape(str(node.get("role", "gate")))
    badges = f'<span class="badge {badge_class(cc, limits["max_cc"])}">CC {cc}/{limits["max_cc"]}</span><span class="badge {badge_class(nesting, limits["max_nesting"])}">Nesting {nesting}/{limits["max_nesting"]}</span>'
    input_rows = [f'<div class="port in">◀ {html.escape(port.get("name", ""))}: {html.escape(port.get("data_type", ""))}</div>' for port in node.get("inputs", [])]
    output_rows = [f'<div class="port out">{html.escape(port.get("name", ""))}: {html.escape(port.get("data_type", ""))} ▶</div>' for port in node.get("outputs", [])]
    ports = "".join(input_rows + output_rows)
    return f'<g class="node" data-node="{node_id}" transform="translate({x},{y})" tabindex="0" role="button"><rect class="card" width="{CARD_W}" height="{CARD_H}" rx="12"/><text class="title" x="14" y="24">{title}</text><text class="role" x="14" y="42">{role} · {node_id}</text><foreignObject x="12" y="49" width="226" height="30"><div xmlns="http://www.w3.org/1999/xhtml" class="badges">{badges}</div></foreignObject><foreignObject x="12" y="81" width="226" height="65"><div xmlns="http://www.w3.org/1999/xhtml" class="ports">{ports}</div></foreignObject></g>'


def summary(data):
    nodes = data.get("nodes", [])
    ccs = [int(node.get("cc", 0)) for node in nodes]
    nestings = [int(node.get("max_nesting", 0)) for node in nodes]
    limits = data.get("limits", {"max_cc": 4, "max_nesting": 1})
    return summarize_values(data, ccs, nestings, limits)


def summarize_values(data, ccs, nestings, limits):
    violations = sum(cc > limits["max_cc"] for cc in ccs) + sum(depth > limits["max_nesting"] for depth in nestings)
    return {"max_cc": max(ccs, default=0), "avg_cc": round(mean(ccs), 2), "max_nesting": max(nestings, default=0), "nodes": len(ccs), "wires": len(data.get("edges", [])), "violations": violations}


def mean(values):
    return sum(values) / len(values) if values else 0


def document(data):
    nodes_data = data.get("nodes", [])
    positions = node_positions(nodes_data)
    width, max_y = dimensions(positions)
    wires, nodes = diagram_parts(data, nodes_data, positions)
    metrics = summary(data)
    stat_items = stat_rows(metrics)
    manifest = safe_manifest_text(data)
    return render_page(data, metrics, stat_items, wires, nodes, manifest, width, max_y)


def dimensions(positions):
    ys = [position[1] for position in positions.values()]
    xs = [position[0] for position in positions.values()]
    return max(WIDTH, max(xs, default=0) + CARD_W + 40), max(ys, default=0) + CARD_H + 40


def diagram_parts(data, nodes_data, positions):
    limits = data.get("limits", {"max_cc": 4, "max_nesting": 1})
    wire_markup = "".join(wire_svg(edge, nodes_data, positions) for edge in data.get("edges", []))
    node_markup = "".join(node_svg(node, positions.get(node.get("id"), (0, 0)), limits) for node in nodes_data)
    return wire_markup, node_markup


def stat_rows(metrics):
    values = (("Max CC", metrics["max_cc"]), ("Avg CC", metrics["avg_cc"]), ("Max nesting", metrics["max_nesting"]), ("Nodes", metrics["nodes"]), ("Wires", metrics["wires"]), ("Violations", metrics["violations"]))
    return [f'<span><b>{label}</b> {value}</span>' for label, value in values]


def render_page(data, metrics, stat_items, wires, nodes, manifest, width, max_y):
    alert = alert_text(metrics)
    color = alert_color(metrics)
    title = html.escape(str(data.get("name", "Circuit")))
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(str(data.get("name", "Circuit")))} circuit</title>
<style>
:root{{color-scheme:dark;--bg:#0b1220;--panel:#111c2f;--line:#29415f;--text:#e6edf7;--muted:#9bb0c9;--green:#32d583;--red:#ff667a;--blue:#6ea8fe}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:14px system-ui,sans-serif}}header{{padding:22px 28px;background:var(--panel);border-bottom:1px solid var(--line)}}h1{{margin:0 0 12px;font-size:22px}}#summary{{display:flex;flex-wrap:wrap;gap:10px}}#summary span,.badge{{background:#1b2b43;border:1px solid var(--line);border-radius:999px;padding:5px 10px}}#summary b{{color:var(--muted)}}#alert{{margin-top:12px;color:{color};font-weight:700}}main{{padding:20px;overflow:auto}}svg{{display:block;min-width:{width}px;background:linear-gradient(180deg,#0d1728,#0b1220);border:1px solid var(--line);border-radius:14px}}.wire path{{fill:none;stroke:#58708c;stroke-width:2;transition:stroke .15s,opacity .15s}}.wire text{{fill:var(--muted);font-size:10px;text-anchor:middle}}.node{{cursor:pointer;outline:none}}.card{{fill:#14243a;stroke:#466486;stroke-width:1.5}}.node:hover .card,.node.selected .card{{stroke:var(--blue);stroke-width:3}}.title{{fill:var(--text);font-size:14px;font-weight:700}}.role{{fill:var(--muted);font-size:10px}}.badges,.ports{{color:var(--text);font:10px system-ui,sans-serif}}.badge{{font-size:9px;padding:3px 6px;margin-right:5px}}.good{{color:var(--green)}}.bad{{color:var(--red);border-color:var(--red)}}.port{{padding:2px 0;color:#c3d4e8;white-space:nowrap}}.wire.dim{{opacity:.12}}.wire.active path{{stroke:#ffc857;stroke-width:4}}details{{margin:0 20px 24px;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px}}pre{{white-space:pre-wrap;overflow:auto;max-height:420px;color:#c3d4e8}}.hint{{color:var(--muted);margin:0 0 12px}}
</style></head><body><header><h1>{title}</h1><div id="summary">{"".join(stat_items)}</div><div id="alert">{alert}</div></header><main><p class="hint">Hover or select a node to highlight connected upstream and downstream wires. Tab + Enter selects a node.</p><svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{max_y}" viewBox="0 0 {width} {max_y}"><defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#58708c"/></marker></defs>{wires}{nodes}</svg></main><details><summary>Embedded circuit manifest (JSON)</summary><pre id="manifest">{html.escape(manifest)}</pre></details><script>
(()=>{{const wires=[...document.querySelectorAll('.wire')];const nodes=[...document.querySelectorAll('.node')];function connected(id){{const up=new Set([id]);const down=new Set([id]);let changed=true;while(changed){{changed=false;for(const wire of wires){{const source=wire.dataset.source;const target=wire.dataset.target;if(down.has(source)&&!down.has(target)){{down.add(target);changed=true}}if(up.has(target)&&!up.has(source)){{up.add(source);changed=true}}}}}}return new Set([...up,...down])}}function highlight(id){{const related=connected(id);wires.forEach((wire)=>{{const active=related.has(wire.dataset.source)&&related.has(wire.dataset.target);wire.classList.toggle('active',active);wire.classList.toggle('dim',!active)}});nodes.forEach((node)=>node.classList.toggle('selected',node.dataset.node===id))}}function clear(){{wires.forEach((wire)=>wire.classList.remove('active','dim'));nodes.forEach((node)=>node.classList.remove('selected'))}}nodes.forEach((node)=>{{node.addEventListener('mouseenter',()=>highlight(node.dataset.node));node.addEventListener('mouseleave',clear);node.addEventListener('click',()=>highlight(node.dataset.node));node.addEventListener('keydown',(event)=>{{if(event.key==='Enter'||event.key===' ')highlight(node.dataset.node)}})}})}})();
</script></body></html>'''


def alert_text(metrics):
    return "Pass: all declared metrics are within limits." if metrics["violations"] == 0 else f"FAIL: {metrics['violations']} declared metric violation(s)."


def alert_color(metrics):
    return "var(--green)" if metrics["violations"] == 0 else "var(--red)"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document(data), encoding="utf-8", newline="\n")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
