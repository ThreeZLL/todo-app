import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "D:/todo-app/outputs/excel-compare-examples";
await fs.mkdir(outputDir, { recursive: true });

function styleSheet(sheet, usedRange, headerRange, numericRanges = []) {
  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(1);
  sheet.getRange(usedRange).format = {
    font: { name: "Microsoft YaHei", size: 10, color: "#334155" },
    verticalAlignment: "center"
  };
  sheet.getRange(headerRange).format = {
    fill: "#2563EB",
    font: { name: "Microsoft YaHei", size: 10, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    rowHeight: 28,
    borders: { preset: "outside", style: "thin", color: "#1D4ED8" }
  };
  for (const range of numericRanges) sheet.getRange(range).format.numberFormat = "#,##0";
}

function createWorkbook(version) {
  const revised = version === "revised";
  const workbook = Workbook.create();
  const projects = workbook.worksheets.add("项目清单");
  const projectRows = revised
    ? [
        ["编号", "项目名称", "负责人", "状态", "预算（元）", "实际支出（元）", "执行率"],
        [1, "智能客服升级", "张亮亮", "进行中", 180000, 92000, null],
        [2, "数据中台建设", "李敏", "已完成", 260000, 258000, null],
        [3, "移动办公改造", "", "进行中", 120000, 76000, null],
        [4, "知识库建设（二期）", "陈晨", "待实施", 95000, 0, null],
        [5, "智能报表平台", "王强", "待实施", 150000, 0, null]
      ]
    : [
        ["编号", "项目名称", "负责人", "状态", "预算（元）", "实际支出（元）", "执行率"],
        [1, "智能客服升级", "张亮亮", "进行中", 180000, 86000, null],
        [2, "数据中台建设", "李敏", "进行中", 260000, 210000, null],
        [3, "移动办公改造", "赵磊", "待实施", 120000, 0, null],
        [4, "知识库建设", "陈晨", "待实施", 90000, 0, null]
      ];
  const projectRange = "A1:G" + projectRows.length;
  projects.getRange(projectRange).values = projectRows;
  projects.getRange("G2").formulas = [["=IF(E2=0,0,F2/E2)"]];
  projects.getRange("G2:G" + projectRows.length).fillDown();
  styleSheet(projects, projectRange, "A1:G1", ["E2:F20"]);
  projects.getRange("G2:G" + projectRows.length).format.numberFormat = "0.0%";
  projects.getRange("A2:G" + projectRows.length).format.borders = {
    insideHorizontal: { style: "thin", color: "#E2E8F0" },
    bottom: { style: "thin", color: "#CBD5E1" }
  };
  projects.getRange("A:A").format.columnWidth = 8;
  projects.getRange("B:B").format.columnWidth = 24;
  projects.getRange("C:D").format.columnWidth = 14;
  projects.getRange("E:G").format.columnWidth = 16;
  projects.getRange("A2:A" + projectRows.length).format.horizontalAlignment = "center";
  projects.getRange("D2:D" + projectRows.length).format.horizontalAlignment = "center";
  projects.getRange("A2:G" + projectRows.length).format.rowHeight = 25;

  const budget = workbook.worksheets.add("季度预算");
  const budgetRows = revised
    ? [
        ["费用类别", "第一季度", "第二季度", "第三季度", "第四季度", "年度合计"],
        ["软件采购", 52000, 43000, 38000, 47000, null],
        ["硬件设备", 80000, 25000, 60000, 30000, null],
        ["技术服务", 32000, 36000, 42000, 45000, null],
        ["培训费用", 10000, 12000, 15000, 18000, null],
        ["差旅费用", 8000, 9000, 11000, 12000, null]
      ]
    : [
        ["费用类别", "第一季度", "第二季度", "第三季度", "第四季度", "年度合计"],
        ["软件采购", 50000, 40000, 35000, 45000, null],
        ["硬件设备", 80000, 30000, 60000, 30000, null],
        ["技术服务", 30000, 35000, 40000, 45000, null],
        ["培训费用", 10000, 12000, 15000, 18000, null],
        ["差旅费用", 8000, 9000, 10000, 12000, null]
      ];
  const budgetRange = "A1:F" + budgetRows.length;
  budget.getRange(budgetRange).values = budgetRows;
  budget.getRange("F2").formulas = [["=SUM(B2:E2)"]];
  budget.getRange("F2:F" + budgetRows.length).fillDown();
  styleSheet(budget, budgetRange, "A1:F1", ["B2:F20"]);
  budget.getRange("A2:F" + budgetRows.length).format.borders = {
    insideHorizontal: { style: "thin", color: "#E2E8F0" },
    bottom: { style: "thin", color: "#CBD5E1" }
  };
  budget.getRange("A:A").format.columnWidth = 18;
  budget.getRange("B:F").format.columnWidth = 15;
  budget.getRange("A2:F" + budgetRows.length).format.rowHeight = 25;
  return workbook;
}

const builds = [
  ["Excel比对示例_主版本.xlsx", "base"],
  ["Excel比对示例_对比版本.xlsx", "revised"]
];

for (const [name, version] of builds) {
  const workbook = createWorkbook(version);
  const projectPreview = await workbook.render({ sheetName: "项目清单", range: "A1:G8", scale: 1.5, format: "png" });
  await fs.writeFile(outputDir + "/" + version + "_项目清单.png", new Uint8Array(await projectPreview.arrayBuffer()));
  const budgetPreview = await workbook.render({ sheetName: "季度预算", range: "A1:F8", scale: 1.5, format: "png" });
  await fs.writeFile(outputDir + "/" + version + "_季度预算.png", new Uint8Array(await budgetPreview.arrayBuffer()));

  const inspect = await workbook.inspect({
    kind: "table",
    range: "项目清单!A1:G8",
    include: "values,formulas",
    tableMaxRows: 10,
    tableMaxCols: 8
  });
  console.log(name, inspect.ndjson);

  const errors = await workbook.inspect({
    kind: "match",
    searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\?|#N/A",
    options: { useRegex: true, maxResults: 100 },
    summary: "formula error scan"
  });
  console.log(name, errors.ndjson);

  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(outputDir + "/" + name);
}
