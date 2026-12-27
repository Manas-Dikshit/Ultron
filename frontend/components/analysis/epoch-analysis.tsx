/* Ultron - Epoch Analysis Component */
import React from "react";

export const EpochAnalysis = ({
  epochs,
  epochDuration,
}: {
  epochs: Array<{
    index: number;
    startTime: number;
    endTime: number;
    averageAmplitude: number;
    dominantFrequency: number;
  }>;
  epochDuration: number;
}) => {
  const totalDuration = epochs.length * epochDuration;
  return (
    <div className="h-64 bg-gray-800 rounded-lg p-4">
      <h3 className="text-sm text-gray-400 mb-2">Epoch Analysis</h3>
      <div className="grid grid-cols-2 gap-2">
        <div>
          <span className="font-medium">Total epochs:</span> {epochs.length}
        </div>
        <div>
          <span className="font-medium">Duration:</span> {totalDuration.toFixed(1)} s
        </div>
        <div>
          <span className="font-medium">Avg amplitude:</span> {
            epochs.reduce(
              (sum, e) => sum + e.averageAmplitude,
              0
            ) / epochs.length
          }.toFixed(2)} µV
        </div>
        <div>
          <span className="font-medium">Dominant freq.:</span> {
            epochs.reduce(
              (sum, e) => sum + e.dominantFrequency,
              0
            ) / epochs.length
          }.toFixed(2) Hz
        </div>
      </div>
      <p className="text-caption text-xs text-gray-400 mt-2">
        Epoch duration: {epochDuration.toFixed(1)} s
      </p>
    </div>
  );
};

type { EpochAnalysisProps } from "./types";