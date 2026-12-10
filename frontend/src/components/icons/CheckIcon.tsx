import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function CheckIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M20 6 9 17l-5-5" />
    </Icon>
  );
}
