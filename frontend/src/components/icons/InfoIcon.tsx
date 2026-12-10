import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function InfoIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5" />
      <path d="M12 7.5h.01" />
    </Icon>
  );
}
