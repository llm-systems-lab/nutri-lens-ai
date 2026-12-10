import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function ClockIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </Icon>
  );
}
