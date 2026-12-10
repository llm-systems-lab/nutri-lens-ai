import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function PencilIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4Z" />
    </Icon>
  );
}
