/* Ultron - Signal Quality Analysis Component */
import React from "react";

export const QualityAnalysis = ({
  flatChannels,
  saturatedChannels,
  noisyChannels,
  powerLineInterference,
}: {
  flatChannels: string[];
  saturatedChannels: string[];
  noisyChannels: string[];
  powerLineInterference: {
    frequency: number;
    severity: "low" | "medium" | "high";
    affectedChannels: string[];
  };
}) => {
  return (
    <div className="h-64 bg-gray-800 rounded-lg p-4">
      <h3 className="text-sm text-gray-400 mb-2">Signal Quality Assessment</h3>
      <div className="grid grid-cols-2 gap-2">
        <div>
          <span className="font-medium text-red-400">Flat:</span> {flatChannels.length}
          {flatChannels.length > 0 && (
            <span className="text-xs text-red-300 ml-1">
              {flatChannels.join(", ")}
            </span>
          )}
        </div>
        <div>
          <span className="font-medium text-orange-400">Saturated:</span> {saturatedChannels.length}
        </div>
        <div>
          <span className="font-medium text-yellow-400">Noisy:</span> {noisyChannels.length}
        </div>
        <div>
          <span className="font-medium text-cyan-400">
            Power-line: {powerLineInterference.frequency} Hz
          </span>
        </div>
      </div>
      <p className="text-caption text-xs text-gray-400 mt-2">
        Overall quality: {'{'}{'}{'}
        {flatChannels.length === 0 && saturatedChannels.length === 0 &&
        noisyChannels.length === 0 && powerLineInterference.severity === "low"
          ? "Good"
          : "Needs attention"
        }}{'}'}{'}'}
      </p>
    </div>
  );
};

type { QualityAnalysisProps } from "./types";