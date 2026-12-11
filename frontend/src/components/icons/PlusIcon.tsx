import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function PlusIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M12 5v14M5 12h14" />
    </Icon>
  );
}
