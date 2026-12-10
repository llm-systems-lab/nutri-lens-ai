import { Icon, type IconProps } from "@chakra-ui/react";

export function LogoMark(props: IconProps) {
  return (
    <Icon viewBox="0 0 32 32" {...props}>
      <defs>
        <linearGradient id="lens-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#087F5B" />
          <stop offset="100%" stopColor="#C5E86C" />
        </linearGradient>
      </defs>
      <circle cx="16" cy="16" r="13" fill="url(#lens-grad)" opacity="0.16" />
      <circle cx="16" cy="16" r="13" stroke="url(#lens-grad)" strokeWidth="1.8" fill="none" />
      <circle cx="16" cy="16" r="6.5" stroke="url(#lens-grad)" strokeWidth="1.8" fill="none" />
      <circle cx="16" cy="16" r="2.4" fill="url(#lens-grad)" />
    </Icon>
  );
}
