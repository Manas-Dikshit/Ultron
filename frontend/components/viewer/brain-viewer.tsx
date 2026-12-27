/* Ultron - Brain Topography / Viewer Component */
import React from "react";

export const BrainViewer = ({
  electrodePositions,
  channelData,
}: {
  electrodePositions: {
    name: string;
    x: number;
    y: number;
  }[];
  channelData: {
    name: string;
    value: number;
  }[];
}) => {
  // In a full implementation, this would render an electrode placement map
  // (10-20 system) with color-coded channel amplitudes
  return (
    <div className="h-80 bg-gray-800 rounded-lg p-4">
      <h3 className="text-sm text-gray-400 mb-2">Brain Topography</h3>
      <p className="text-xs text-gray-500">
        Displaying {channelData.length} channel amplitudes on electrode map
      </p>
      <div className="h-48 bg-gray-700 rounded overflow-hidden flex items-center justify-center">
        <span className="text-xs text-gray-400">
          Electrode map placeholder
        </span>
      </div>
      <p className="text-caption text-xs text-gray-400 mt-2">
        Click for detailed electrode information
        {" "}
        <a
          href="https://www.montrealneurological.utoronto.ca/standard-talairach-daemon-tool"
          target="_blank"
          className="underline text-primary text-xs"
        >
          Montreal Neurological Institute
        </a>
      </p>
    </div>
  );
};

type { BrainViewerProps } from "./types";