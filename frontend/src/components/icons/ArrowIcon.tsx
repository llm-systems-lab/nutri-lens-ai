import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function ArrowIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M5 12h14m0 0-6-6m6 6-6 6" />
    </Icon>
  );
}
