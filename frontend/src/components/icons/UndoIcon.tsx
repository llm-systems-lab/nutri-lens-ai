import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function UndoIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M9 14 4 9l5-5" />
      <path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11" />
    </Icon>
  );
}
