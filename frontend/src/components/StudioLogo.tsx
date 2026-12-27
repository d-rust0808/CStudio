import React from "react";

interface StudioLogoProps {
  size?: number;
}

export function StudioLogo({ size = 28 }: StudioLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <rect
        x="1.5"
        y="1.5"
        width="29"
        height="29"
        rx="7.5"
        fill="#141417"
        stroke="rgba(255,255,255,0.14)"
        strokeWidth="1.2"
      />
      <rect
        x="6.5"
        y="8.5"
        width="19"
        height="15"
        rx="2.5"
        stroke="#FAFAFA"
        strokeWidth="1.6"
      />
      <path
        d="M14 12.75L19.25 16L14 19.25V12.75Z"
        fill="#F59E0B"
      />
      <circle cx="9.25" cy="11.25" r="1" fill="#71717A" />
      <circle cx="22.75" cy="20.75" r="1" fill="#71717A" />
    </svg>
  );
}
