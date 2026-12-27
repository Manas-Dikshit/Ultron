/* Ultron - Frequency Chart Component */
import React from "react";

export const FrequencyChart = ({
  bandPowerData,
  channelNames,
}: {
  bandPowerData: {
    channel: string;
    delta: number;
    theta: number;
    alpha: number;
    beta: number;
    gamma: number;
  }[];
  selectedChannel?: string;
}) => {
  // In a full implementation, this would use Plotly or Chart.js
  // For now, render a placeholder showing the data structure
  return (
    <div className="h-64 bg-gray-800 rounded-lg p-4">
      <h3 className="text-sm text-gray-400 mb-2">Frequency Band Power</h3>
      <p className="text-xs text-gray-500">
        Channel: {selectedChannel || "All Channels"}
      </p>
      <div className="grid grid-cols-2 gap-2 text-sm">
        <div>
          <span className="font-medium text-primary">Delta:</span> {(
            bandPowerData[0]?.delta || 0
          ).toFixed(2)} µV²
          <span className="text-gray-400"> (0.5-4 Hz)</span>
        </div>
        <div>
          <span className="font-medium text-success">Alpha:</span> {(
            bandPowerData[0]?.alpha || 0
          ).toFixed(2)} µV²
          <span className="text-gray-400"> (8-13 Hz)</span>
        </div>
        <div>
          <span className="font-medium text-warning">Beta:</span> {(
            bandPowerData[0]?.beta || 0
          ).toFixed(2)} µV²
          <span className="text-gray-400"> (13-30 Hz)</span>
        </div>
        <div>
          <span className="font-medium text-critical">Gamma:</span> {(
            bandPowerData[0]?.gamma || 0
          ).toFixed(2)} µV²
          <span className="text-gray-400"> (30-100 Hz)</span>
        </div>
      </div>
    </div>
  );
};

type { FrequencyChartProps } from "./types";