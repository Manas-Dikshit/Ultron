/* Ultron - Connectivity Chart Component */
import React from "react";

export const ConnectivityChart = ({
  correlationMatrix,
  channelNames,
}: {
  correlationMatrix: number[][];
  channelNames: string[];
}) => {
  // In a full implementation, this would display a heatmap or network graph
  // for the connectivity matrix
  return (
    <div className="h-64 bg-gray-800 rounded-lg p-4">
      <h3 className="text-sm text-gray-400 mb-2">Functional Connectivity</h3>
      <p className="text-xs text-gray-500">
        Pearson correlation matrix between {channelNames.length} channels
      </p>
      <div className="h-48 bg-gray-700 rounded overflow-hidden">
        {/* Placeholder for heatmap */}
        <div className="h-full w-full bg-gray-600 rounded">
          <span className="absolute inset-0 flex items-center justify-center text-xs text-gray-400">
            Heatmap placeholder
          </span>
        </div>
      </div>
      <p className="text-caption text-xs text-gray-400 mt-2">
        Click for full correlation details
      </p>
    </div>
  );
};

type { ConnectivityChartProps } from "./types";