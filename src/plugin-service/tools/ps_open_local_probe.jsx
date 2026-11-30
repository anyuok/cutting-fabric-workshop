// Local Photoshop evaluation only. Open RGB, never an annotated PSD.
var probePreset = arguments.length ? String(arguments[0]) : 'back';
var probeSources = {
    back: 'E:/Documents/ChatGPT/Garment pattern pieces/reference/back-hoodie/source.png',
    front: 'E:/Documents/ChatGPT/Garment pattern pieces/reference/panel-materials/dataset/samples/62e0dbc6df4c49bba47ca0c621cfb6c0/image.png',
    lapel: 'E:/Documents/ChatGPT/Garment pattern pieces/reference/multi-style-check/style3/image.png'
};
if (!probeSources[probePreset]) throw new Error('Unknown RGB test image');
var probeSource = new File(probeSources[probePreset]);
var openedProbe = app.open(probeSource);
var localProbe = openedProbe.duplicate('PSOfflineTrial-' + probePreset);
openedProbe.close(SaveOptions.DONOTSAVECHANGES);
app.activeDocument = localProbe;
app.version + ' | ' + localProbe.name + ' | ' + localProbe.width.as('px') + 'x' + localProbe.height.as('px');
