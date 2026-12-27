/* Ultron - Channel Info Component */
import React from "react";

export const ChannelInfo = ({
  name,
  channelType = "EEG",
  units = "µV",
}: {
  name: string;
  channelType?: string;
  units?: string;
}) => {
  return (
    <div className="flex items-center gap-2">
      <span className="w-3 h-3 rounded-full" style={{ background: "#5B8CFF" }} />
      <span className="text-sm text-gray-400">{name}</span>
      <span className="ml-auto text-xs text-gray-400">{channelType}</span>
      <span className="ml-2 text-xs text-gray-400">{units}</span>
    </div>
  );
};

export type { ChannelInfoProps } from "./types";