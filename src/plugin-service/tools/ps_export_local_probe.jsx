// Export only a selection created on our isolated RGB test document.
var probeDoc = app.activeDocument;
if (probeDoc.name.indexOf('PSOfflineTrial-') !== 0) throw new Error('Active document is not an isolated test image');
var probeBounds = probeDoc.selection.bounds;
var probeAlpha = probeDoc.channels.add();
probeAlpha.name = 'ProbeSelection';
probeDoc.selection.store(probeAlpha);
var maskDoc;
try {
    maskDoc = probeDoc.duplicate('PSOfflineTrial-mask-export');
    maskDoc.flatten();
    maskDoc.activeChannels = [maskDoc.channels[0], maskDoc.channels[1], maskDoc.channels[2]];
    var black = new SolidColor(); black.rgb.red = black.rgb.green = black.rgb.blue = 0;
    var white = new SolidColor(); white.rgb.red = white.rgb.green = white.rgb.blue = 255;
    maskDoc.selection.selectAll(); maskDoc.selection.fill(black);
    maskDoc.selection.load(maskDoc.channels.getByName('ProbeSelection'));
    maskDoc.selection.fill(white); maskDoc.selection.deselect();
    maskDoc.channels.getByName('ProbeSelection').remove();
    maskDoc.changeMode(ChangeMode.GRAYSCALE);
    var resultFolder = new Folder('E:/Documents/ChatGPT/Garment pattern pieces/reference/paid-local-ps');
    if (!resultFolder.exists) resultFolder.create();
    maskDoc.saveAs(new File(resultFolder.fsName + '/' + probeDoc.name + '-selection.png'), new PNGSaveOptions(), true, Extension.LOWERCASE);
} finally {
    if (maskDoc) maskDoc.close(SaveOptions.DONOTSAVECHANGES);
    app.activeDocument = probeDoc;
    probeAlpha.remove();
}
probeDoc.name + ' | selection saved';
