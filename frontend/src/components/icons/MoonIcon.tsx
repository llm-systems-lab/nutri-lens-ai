import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function MoonIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M21 12.8A8.5 8.5 0 1 1 11.2 3a6.6 6.6 0 0 0 9.8 9.8Z" />
    </Icon>
  );
}
