// affinity_place.js - arranges a drafter handoff; draws no new linework. Run through the Affinity MCP execute_script, prefixed by `const JOB = {...};`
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

const folder = app.userDesktopPath + '/3body-affinity/' + JOB.folder + '/';
// A copy from an earlier run may still be open: close only this job's two staged files, never the owner's documents.
const norm = q => String(q).replace(/[\\]/g, '/').toLowerCase();
const mine = [folder + JOB.document, folder + JOB.drawing].map(norm);
for (const d of [...Document.all]) if (mine.includes(norm(d.path))) d.close();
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

// No title bar unless the spec asks: the frame layer's strip along the top edge (and its text) is removed. The
// frame outline and the kop at the foot stay as the template draws them.
if (!JOB.title_bar) {
  const band = [];
  for (const frame of spread.children) {
    const top = frame.spreadBaseBox.y;
    for (const c of all(frame)) {
      const b = c.spreadBaseBox;
      if (b.y - top < 0.5 * PX && b.y + b.height - top < 14 * PX && c.parent.isSameNode(frame)
          && (c.constructor.name === 'ArtTextNode' || b.width > 0.9 * frame.spreadBaseBox.width)) band.push(c);
    }
  }
  if (band.length) doc.deleteSelection(select(band));
}

const add = (defs, parent) => {
  const builder = AddChildNodesCommandBuilder.create();
  if (parent) builder.setInsertionTarget(parent);
  for (const d of defs) builder.addNode(d);
  const cmd = builder.createCommand(false, NodeChildType.Main);
  doc.executeCommand(cmd);
  return cmd.newNodes;
};
const layer = name => add([ContainerNodeDefinition.create(name)])[0];

// 2. Drawing: rebuild every vector path of the PDF. The Rhino sheet notation (ANNO: scale bar, markers, panel frame,
//    titles) stays unclipped on its own layer; the Rhino page frame is left out, the template supplies it.
const sheetWidth = [...source.spreads][0].spreadBaseBox.width;
const paths = [], notation = [], labels0 = [];
const collect = (node, anno) => {
  for (const c of node.children) {
    const note = anno || c.userDescription === 'ANNO';
    if (c.constructor.name === 'ArtTextNode') labels0.push(c);
    else if ((c.isPolyCurveNode || c.isShapeNode) && !(note && c.spreadBaseBox.width > 0.9 * sheetWidth)) {
      (note ? notation : paths).push(c);
    }
    collect(c, note);
  }
};
for (const s of source.spreads) collect(s, false);
if (!paths.length) throw new Error('no vector paths in ' + JOB.drawing);
const ink = paths[0].penFillDescriptor;       // the Rhino black, reused for leaders and anchors
const move = Transform.createTranslate(shift[0], shift[1]).multiply(Transform.createScale(K, K));
const widths = new Map();
const pathDef = p => {
  const curves = p.polyCurve.clone().transform(move.multiply(p.baseToSpreadTransform));
  const style = p.lineStyle.clone();
  style.weight = p.lineWeight * K;
  return [(style.weight / PX).toFixed(2), PolyCurveNodeDefinition.create(curves,
    p.hasBrushFill ? p.brushFillDescriptor : FillDescriptor.createNone(), p.penFillDescriptor, LineStyleDescriptor.create(style),
    FillDescriptor.createNone())];
};
for (const p of paths) {
  const [mm, def] = pathDef(p);
  if (!widths.has(mm)) widths.set(mm, []);
  widths.get(mm).push(def);
}

const drawing = layer('A-DRAWING-1-50');
for (const [mm, defs] of [...widths].sort()) add(defs, add([ContainerNodeDefinition.create(mm + ' mm')], drawing)[0]);
// The PDF's view crop is not carried by the paths: clip the drawing inside invisible rectangles (view window + panels).
const window_ = PolyCurve.create();
for (const [cx, cy, cw, ch] of JOB.clip_mm) {
  window_.addCurve(Curve.createRectangle({ x: cx * PX + shift[0], y: cy * PX + shift[1], width: cw * PX, height: ch * PX }));
}
const clipDef = PolyCurveNodeDefinition.create(window_, FillDescriptor.createNone(), FillDescriptor.createNone(),
  LineStyleDescriptor.createDefault(0), FillDescriptor.createNone());
clipDef.userDescription = 'A-CLIP';
const [clip] = add([clipDef]);
doc.executeCommand(DocumentCommand.createMoveNodes(select([drawing]), clip, NodeMoveType.Inside, NodeChildType.Main));

// 3. Callout column: every route and text position is planned by affinity_layout.py from the handoff anchors.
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
JOB.notes.forEach((note, i) => {
  const [x, y] = [note.at[0] + JOB.shift_mm[0], note.at[1] + JOB.shift_mm[1]];
  note.route.slice(1).forEach((q, k) => {
    const p = note.route[k];
    strokes.push(line(Curve.createLineXY(p[0] * PX, p[1] * PX, q[0] * PX, q[1] * PX), 0.13));
  });
  strokes.push(line(Curve.createEllipse({ x: (x - 0.7) * PX, y: (y - 0.7) * PX, width: 1.4 * PX, height: 1.4 * PX }),
    0.13, ink));
  labels.push(text(note.label, note.text_at[0], note.text_at[1] + 0.35 * JOB.head_mm,
    JOB.font.head, JOB.head_mm));
});
add(strokes, leaders);
add(labels, textLayer);
if (notation.length) add(notation.map(p => pathDef(p)[1]), layer('A-NOTATION-RHINO'));
// Rhino text stays text: same words and font; size from the node's own scale (PDF points to pixels); the baseline
// is the bottom of the node's box.
const rhinoText = labels0.map(t => {
  const ga = t.story.getGlyphAtts(0), T = t.baseToSpreadTransform, b = t.spreadBaseBox;
  return text(t.story.text, (b.x * K + shift[0]) / PX, ((b.y + b.height) * K + shift[1]) / PX, ga.font.postscriptName,
    ga.height * T.data[0] * K / PX);
});
if (rhinoText.length) add(rhinoText, textLayer);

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
