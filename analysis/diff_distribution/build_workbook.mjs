import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const baseDir = path.resolve("analysis/diff_distribution");
const payload = JSON.parse(await fs.readFile(path.join(baseDir, "distribution_summary.json"), "utf8"));
const workbook = Workbook.create();
const summarySheet = workbook.worksheets.add("Summary");
const detailsSheet = workbook.worksheets.add("Details");

const font = "Arial";
const navy = "#17365D";
const blue = "#4472C4";
const lightBlue = "#D9EAF7";
const teal = "#2F75B5";
const orange = "#ED7D31";
const gray = "#666666";

summarySheet.showGridLines = false;
detailsSheet.showGridLines = false;

summarySheet.getRange("A1").values = [["QLCoder CVE diff line distribution"]];
summarySheet.getRange("A1").format.font = { name: font, size: 16, bold: true, color: navy };
summarySheet.getRange("A2").values = [["Scope: 170 complete CVEs."]];
summarySheet.getRange("A3").values = [["Method: before/after lines are deleted/added lines in each patch; --- and +++ file headers are excluded."]];
summarySheet.getRange("A2:N3").format.font = { name: font, size: 10, italic: true, color: gray };

const metricLabels = {
  diff_total_lines: "Diff physical lines",
  before_changed_lines: "Before repair: deleted lines",
  after_changed_lines: "After repair: added lines",
  changed_lines_total: "Total changed lines",
  files_changed: "Files changed",
};
const statKeys = ["count", "min", "p25", "median", "mean", "p75", "p90", "p95", "max", "total"];
const statLabels = ["Samples", "Min", "P25", "Median", "Mean", "P75", "P90", "P95", "Max", "Total"];
const summaryRows = [["Metric", ...statLabels]];
for (const [key, label] of Object.entries(metricLabels)) {
  summaryRows.push([label, ...statKeys.map((stat) => payload.summary[key][stat])]);
}
summarySheet.getRange("A5").write(summaryRows);
summarySheet.getRange("A5:K10").format.font = { name: font, size: 10 };
summarySheet.getRange("A5:K5").format.fill = navy;
summarySheet.getRange("A5:K5").format.font = { name: font, size: 10, bold: true, color: "#FFFFFF" };
summarySheet.getRange("A5:K5").format.horizontalAlignment = "center";
summarySheet.getRange("B6:K10").setNumberFormat("#,##0.0");
summarySheet.getRange("A6:A10").format.fill = lightBlue;
summarySheet.getRange("A6:A10").format.font = { name: font, size: 10, bold: true, color: navy };
summarySheet.getRange("A5:K10").format.borders = { preset: "outside", style: "thin", color: "#A6A6A6" };

const bins = payload.histograms.diff_total_lines.map((row) => row.bin);
const histogramRows = [["Line interval", "Diff lines", "Before deleted", "After added"]];
for (let i = 0; i < bins.length; i += 1) {
  histogramRows.push([
    bins[i],
    payload.histograms.diff_total_lines[i].count,
    payload.histograms.before_changed_lines[i].count,
    payload.histograms.after_changed_lines[i].count,
  ]);
}
summarySheet.getRange("A13").write(histogramRows);
summarySheet.getRange(`A13:D${13 + bins.length}`).format.font = { name: font, size: 10 };
summarySheet.getRange("A13:D13").format.fill = navy;
summarySheet.getRange("A13:D13").format.font = { name: font, size: 10, bold: true, color: "#FFFFFF" };
summarySheet.getRange("A13:D13").format.horizontalAlignment = "center";
summarySheet.getRange(`B14:D${13 + bins.length}`).setNumberFormat("#,##0");

const diffChart = summarySheet.charts.add("bar", summarySheet.getRange(`A13:B${13 + bins.length}`));
diffChart.title = "Distribution of diff physical lines";
diffChart.titleTextStyle.fontSize = 12;
diffChart.titleTextStyle.typeface = font;
diffChart.hasLegend = false;
diffChart.xAxis = { axisType: "textAxis", textStyle: { typeface: font, fontSize: 9 } };
diffChart.yAxis = { numberFormatCode: "0", numberFormatSourceLinked: false, textStyle: { typeface: font, fontSize: 9 } };
diffChart.setPosition("F13", "N28");
if (diffChart.series.items[0]) diffChart.series.items[0].fill = blue;

const beforeAfterChart = summarySheet.charts.add("bar", [
  summarySheet.getRange(`A13:A${13 + bins.length}`),
  summarySheet.getRange(`C13:C${13 + bins.length}`),
  summarySheet.getRange(`D13:D${13 + bins.length}`),
]);
beforeAfterChart.title = "Distribution of changed lines before and after repair";
beforeAfterChart.titleTextStyle.fontSize = 12;
beforeAfterChart.titleTextStyle.typeface = font;
beforeAfterChart.legend = { position: "top", textStyle: { typeface: font, fontSize: 9 } };
beforeAfterChart.xAxis = { axisType: "textAxis", textStyle: { typeface: font, fontSize: 9 } };
beforeAfterChart.yAxis = { numberFormatCode: "0", numberFormatSourceLinked: false, textStyle: { typeface: font, fontSize: 9 } };
beforeAfterChart.setPosition("F30", "N46");
if (beforeAfterChart.series.items[0]) beforeAfterChart.series.items[0].fill = teal;
if (beforeAfterChart.series.items[1]) beforeAfterChart.series.items[1].fill = orange;

const topRows = [...payload.details]
  .sort((a, b) => b.diff_total_lines - a.diff_total_lines)
  .slice(0, 10)
  .map((row) => [row.cve_id, row.repository, row.diff_total_lines, row.before_changed_lines, row.after_changed_lines, row.files_changed]);
summarySheet.getRange("A31").write([["Largest diffs", "Repository", "Diff lines", "Before deleted", "After added", "Files changed"], ...topRows]);
summarySheet.getRange("A31:F31").format.fill = navy;
summarySheet.getRange("A31:F31").format.font = { name: font, size: 10, bold: true, color: "#FFFFFF" };
summarySheet.getRange("A32:F41").format.font = { name: font, size: 10 };
summarySheet.getRange("C32:F41").setNumberFormat("#,##0");

summarySheet.getRange("A1:N46").format.verticalAlignment = "center";
summarySheet.getRange("A:A").format.columnWidth = 29;
summarySheet.getRange("B:B").format.columnWidth = 22;
summarySheet.getRange("C:K").format.columnWidth = 13;
summarySheet.getRange("L:N").format.columnWidth = 11;
summarySheet.getRange("A2:N3").format.rowHeight = 18;

const detailHeaders = [
  "CVE ID", "Repository", "Diff physical lines", "Before deleted lines", "After added lines",
  "Total changed lines", "Net line change", "Files changed", "Binary files", "Diff bytes",
];
const detailRows = payload.details.map((row) => [
  row.cve_id, row.repository, row.diff_total_lines, row.before_changed_lines, row.after_changed_lines,
  row.changed_lines_total, row.net_line_change, row.files_changed, row.binary_files, row.diff_bytes,
]);
detailsSheet.getRange("A1").write([detailHeaders, ...detailRows]);
detailsSheet.getRange(`A1:J${detailRows.length + 1}`).format.font = { name: font, size: 10 };
detailsSheet.getRange("A1:J1").format.fill = navy;
detailsSheet.getRange("A1:J1").format.font = { name: font, size: 10, bold: true, color: "#FFFFFF" };
detailsSheet.getRange("A1:J1").format.horizontalAlignment = "center";
detailsSheet.getRange(`C2:J${detailRows.length + 1}`).setNumberFormat("#,##0");
detailsSheet.getRange("A:A").format.columnWidth = 18;
detailsSheet.getRange("B:B").format.columnWidth = 24;
detailsSheet.getRange("C:J").format.columnWidth = 18;
detailsSheet.freezePanes.freezeRows(1);
detailsSheet.tables.add(`A1:J${detailRows.length + 1}`, true, "CveDiffDetails").style = "TableStyleMedium2";

workbook.recalculate();
const summaryInspect = await workbook.inspect({ kind: "table", sheetId: "Summary", range: "A1:K15", include: "values,formulas", tableMaxRows: 15, tableMaxCols: 11 });
const detailsInspect = await workbook.inspect({ kind: "table", sheetId: "Details", range: "A1:J8", include: "values,formulas", tableMaxRows: 8, tableMaxCols: 10 });
const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!", options: { useRegex: true, maxResults: 100 }, summary: "final formula error scan" });
await fs.writeFile(path.join(baseDir, "verification.txt"), `${summaryInspect.ndjson}\n${detailsInspect.ndjson}\n${errors.ndjson}\n`, "utf8");

const preview = await workbook.render({ sheetName: "Summary", range: "A1:N46", scale: 1, format: "png" });
await fs.writeFile(path.join(baseDir, "cve_diff_distribution_preview.png"), new Uint8Array(await preview.arrayBuffer()));
const detailsPreview = await workbook.render({ sheetName: "Details", range: "A1:J22", scale: 1, format: "png" });
await fs.writeFile(path.join(baseDir, "cve_diff_details_preview.png"), new Uint8Array(await detailsPreview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(baseDir, "cve_diff_line_distribution.xlsx"));
console.log(JSON.stringify({ rows: detailRows.length, output: path.join(baseDir, "cve_diff_line_distribution.xlsx") }));
