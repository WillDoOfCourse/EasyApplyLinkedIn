// Paste into the Google Sheet: Extensions > Apps Script. Then Deploy > New deployment >
// type "Web app", Execute as: Me, Who has access: Anyone. Copy the web app URL into sheet.json.
// The SECRET below must match "secret" in sheet.json; it stops anyone else with the URL from writing.
const SECRET = 'CHANGE_ME';  // any long random string; put the same one in sheet.json

function doPost(e) {
  const d = JSON.parse(e.postData.contents);
  if (d.secret !== SECRET) return ContentService.createTextOutput('forbidden');
  const ss = SpreadsheetApp.getActive();
  const sh = ss.getSheetByName('Jobs') || ss.insertSheet('Jobs');
  if (sh.getLastRow() === 0) {
    sh.appendRow(d.header);
    sh.setFrozenRows(1);
    sh.getRange(1, 1, 1, d.header.length).setFontWeight('bold');
  }
  if (d.rows.length) {
    sh.getRange(sh.getLastRow() + 1, 1, d.rows.length, d.header.length).setValues(d.rows);
  }
  return ContentService.createTextOutput('ok ' + d.rows.length);
}
