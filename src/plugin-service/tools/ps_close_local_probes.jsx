// Close only disposable test copies; preserve every pre-existing user document.
var count = 0;
for (var index = app.documents.length - 1; index >= 0; index--) {
    var doc = app.documents[index];
    if (doc.name.indexOf('PSOfflineTrial-') === 0) {
        doc.close(SaveOptions.DONOTSAVECHANGES);
        count++;
    }
}
'Closed isolated test copies: ' + count;
