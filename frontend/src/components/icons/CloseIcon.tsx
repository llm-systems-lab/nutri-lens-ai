import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function CloseIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M6 6l12 12M18 6 6 18" />
    </Icon>
  );
}
