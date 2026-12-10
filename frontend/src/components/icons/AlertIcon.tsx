import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function AlertIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M12 8v5" />
      <path d="M12 16.5h.01" />
      <path d="M10.3 3.9 2.6 17.4A2 2 0 0 0 4.3 20.4h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
    </Icon>
  );
}
