// affinity_place.js - run through the Affinity MCP execute_script, prefixed by `const JOB = {...};`
// (affinity_job.py writes both). Template copy + Rhino PDF -> one editable sheet, then PNG + PDF.
const { app } = require('/application.js');
const { Document, FileExportOptions, FileExportArea } = require('/document.js');
const { AddChildNodesCommandBuilder, DocumentCommand, NodeChildType, NodeMoveType } = require('/commands.js');
const { ContainerNodeDefinition, PolyCurveNodeDefinition, ArtTextNodeDefinition } = require('/nodes.js');
const { Selection } = require('/selections.js');
const { Curve, PolyCurve, Transform } = require('/geometry.js');
const { LineStyleDescriptor } = require('/linestyle.js');
const { FillDescriptor } = require('/fills.js');
const { StoryBuilder } = require('/storybuilder.js');
const { Font } = require('/fonts.js');
const { GaussianBlurLayerEffect } = require('/layereffects.js');

const folder = app.userDesktopPath + '/3body-affinity/' + JOB.folder + '/';
const doc = Document.load(folder + JOB.document);
const source = Document.load(folder + JOB.drawing);
const PX = doc.dpi / 25.4;                    // target pixels per millimetre
const K = doc.dpi / source.dpi;               // keeps the Rhino scale true
const shift = JOB.shift_mm.map(v => v * PX);

const all = (node, out = []) => { for (const c of node.children) { out.push(c); all(c, out); } return out; };
const select = nodes => { const s = Selection.createEmpty(doc); for (const n of nodes) s.addNode(n); return s; };

// 1. Template: first spread only, and on it only the frame layers.
const spreadCount = [...doc.spreads].length;
if (spreadCount > 1) doc.executeCommand(DocumentCommand.createDeletePages(1, spreadCount - 1));
const spread = [...doc.spreads][0];
const dropped = [...spread.children].filter(c => c.constructor.name === 'ContainerNode'
  ? !JOB.keep_layers.includes(c.userDescription) : c.constructor.name !== 'GroupNode');
if (dropped.length) doc.deleteSelection(select(dropped));

const add = (defs, parent) => {
  const builder = AddChildNodesCommandBuilder.create();
  if (parent) builder.setInsertionTarget(parent);
  for (const d of defs) builder.addNode(d);
  const cmd = builder.createCommand(false, NodeChildType.Main);
  doc.executeCommand(cmd);
  return cmd.newNodes;
};
const layer = name => add([ContainerNodeDefinition.create(name)])[0];

// 2. Drawing: rebuild every vector path of the PDF (its own page frame and label are left out).
const paths = [];
const collect = node => {
  for (const c of node.children) {
    if (c.userDescription === 'ANNO') continue;
    if (c.isPolyCurveNode || c.isShapeNode) paths.push(c);
    collect(c);
  }
};
for (const s of source.spreads) collect(s);
if (!paths.length) throw new Error('no vector paths in ' + JOB.drawing);
const ink = paths[0].penFillDescriptor;       // the Rhino black, reused for leaders and anchors
const move = Transform.createTranslate(shift[0], shift[1]).multiply(Transform.createScale(K, K));
const widths = new Map();
for (const p of paths) {
  const curves = p.polyCurve.clone().transform(move.multiply(p.baseToSpreadTransform));
  const style = p.lineStyle.clone();
  style.weight = p.lineWeight * K;
  const mm = (style.weight / PX).toFixed(2);
  if (!widths.has(mm)) widths.set(mm, []);
  widths.get(mm).push(PolyCurveNodeDefinition.create(curves,
    p.hasBrushFill ? p.brushFillDescriptor : FillDescriptor.createNone(), p.penFillDescriptor, LineStyleDescriptor.create(style),
    FillDescriptor.createNone()));
}

// 3. Soft shades under the drawing: black, blurred, almost transparent. No flat fills.
const shadeLayer = layer('A-SHADE');
for (const [x, y, w, h] of JOB.shades) {
  const rect = { x: x * PX + shift[0], y: y * PX + shift[1], width: w * PX, height: h * PX };
  const poly = PolyCurve.create();
  poly.addCurve(Curve.createEllipse(rect));
  const [node] = add([PolyCurveNodeDefinition.create(poly, ink, FillDescriptor.createNone(),
    LineStyleDescriptor.createDefault(0), FillDescriptor.createNone())], shadeLayer);
  const blur = GaussianBlurLayerEffect.create();
  blur.enabled = true;
  blur.radius = Math.min(h * PX, 100);
  blur.preserveAlpha = false;
  doc.executeCommand(DocumentCommand.createSetGaussianBlurLayerEffect(node.selfSelection, blur));
  doc.setOpacity(0.13, node.selfSelection);
}

const drawing = layer('A-DRAWING-1-50');
for (const [mm, defs] of [...widths].sort()) add(defs, add([ContainerNodeDefinition.create(mm + ' mm')], drawing)[0]);
// The PDF's view crop is not carried by the paths: clip the drawing inside an invisible rectangle.
const [cx, cy, cw, ch] = JOB.clip_mm;
const window_ = PolyCurve.create();
window_.addCurve(Curve.createRectangle({ x: cx * PX + shift[0], y: cy * PX + shift[1], width: cw * PX, height: ch * PX }));
const clipDef = PolyCurveNodeDefinition.create(window_, FillDescriptor.createNone(), FillDescriptor.createNone(),
  LineStyleDescriptor.createDefault(0), FillDescriptor.createNone());
clipDef.userDescription = 'A-CLIP';
const [clip] = add([clipDef]);
doc.executeCommand(DocumentCommand.createMoveNodes(select([drawing]), clip, NodeMoveType.Inside, NodeChildType.Main));

// 4. Margin callout column: dot, horizontal leader, number + head, serif lines.
const leaders = layer('A-ANNO-LEADER');
const textLayer = layer('A-ANNO-TEXT');
const line = (curve, mm, fill) => {
  const poly = PolyCurve.create();
  poly.addCurve(curve);
  return PolyCurveNodeDefinition.create(poly, fill || FillDescriptor.createNone(), ink,
    LineStyleDescriptor.createDefault(mm * PX), FillDescriptor.createNone());
};
const text = (words, x, y, postscript, mm) => {
  const story = StoryBuilder.create().setToArtisticTextDefaultStyle(doc.dpi, doc.format);
  const atts = story.glyphAtts;
  const font = Font.all.find(f => f.postscriptName === postscript);
  if (!font) throw new Error('font not installed: ' + postscript);
  atts.font = font;
  atts.height = mm * PX;
  story.setGlyphAtts(atts);
  story.addText(words);
  return ArtTextNodeDefinition.createFromStoryBuilder({ x: x * PX, y: y * PX }, story);
};
const strokes = [], labels = [];
const column = JOB.column_mm;
JOB.notes.forEach((note, i) => {
  const [x, y] = [note.at[0] + JOB.shift_mm[0], note.at[1] + JOB.shift_mm[1]];
  strokes.push(line(Curve.createLineXY(x * PX, y * PX, (column - 3) * PX, y * PX), 0.13));
  strokes.push(line(Curve.createEllipse({ x: (x - 0.7) * PX, y: (y - 0.7) * PX, width: 1.4 * PX, height: 1.4 * PX }),
    0.13, ink));
  labels.push(text(String(i + 1).padStart(2, '0') + '  ' + note.head, column, y + 1.4, JOB.font.head, 4.0));
  note.text.forEach((t, k) => labels.push(text(t, column, y + 7 + k * 5, JOB.font.body, 3.6)));
});
add(strokes, leaders);
add(labels, textLayer);

// 5. All text on one layer, the frame's labels included.
const stray = all(spread).filter(n => /TextNode$/.test(n.constructor.name) && !n.parent.isSameNode(textLayer));
if (stray.length) {
  doc.executeCommand(DocumentCommand.createMoveNodes(select(stray), textLayer, NodeMoveType.Inside,
    NodeChildType.Main));
}

doc.save();
source.close();
const base = folder + JOB.folder;
for (const [preset, file] of [['PNG', base + '.png'], ['PDF (digital - high quality)', base + '.pdf']]) {
  doc.export(file, FileExportOptions.createWithPresetName(preset), FileExportArea.createForWholeDocument());
}
doc.save();
console.log(JSON.stringify({ ok: true, uuid: doc.sessionUuid, paths: paths.length,
  widths: [...widths].map(([mm, d]) => [mm, d.length]), notes: JOB.notes.length, textMoved: stray.length,
  folder }));
