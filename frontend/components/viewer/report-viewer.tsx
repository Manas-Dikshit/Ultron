/* Ultron - Export / Report Viewer Component */
import React from "react";

export const ReportViewer = ({
  reportTitle,
  reportData,
  exportOptions,
}: {
  reportTitle: string;
  reportData: any;
  exportOptions: "json" | "csv" | "pdf" | "all";
}) => {
  return (
    <div className="h-64 bg-gray-800 rounded-lg p-4">
      <h3 className="text-sm text-gray-400 mb-2">Report: {reportTitle}</h3>
      <p className="text-xs text-gray-500">
        Data: {typeof reportData === "object" ? JSON.stringify(reportData).substring(0, 50) + "..." : reportData}
        {reportData === undefined ? "(no data)" : ""}
      </p>
      <div className="h-24 bg-gray-700 rounded overflow-hidden">
        <span className="absolute inset-0 flex items-center justify-center text-xs text-gray-400">
          Report preview placeholder
        </span>
      </div>
      <div className="flex gap-2 mt-2">
        <Button
          size="sm"
          variant="ghost"
          className="text-sm"
          onClick={() => alert("JSON export triggered")}
        >
          JSON
        </Button>
        <Button
          size="sm"
          variant="ghost"
          className="text-sm"
          onClick={() => alert("CSV export triggered")}
        >
          CSV
        </Button>
        <Button
          size="sm"
          variant="ghost"
          className="text-sm"
          onClick={() => alert("PDF export triggered")}
        >
          PDF
        </Button>
      </div>
    </div>
  );
};

type { ReportViewerProps } from "./types";