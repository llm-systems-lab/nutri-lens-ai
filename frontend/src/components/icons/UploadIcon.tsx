import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function UploadIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5" />
      <path d="M4 15v2.5A2.5 2.5 0 0 0 6.5 20h11a2.5 2.5 0 0 0 2.5-2.5V15" />
    </Icon>
  );
}
