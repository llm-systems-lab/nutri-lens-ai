import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function SparkIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <path d="M12 3.5 13.6 9 19 10.6 13.6 12.2 12 17.7 10.4 12.2 5 10.6 10.4 9z" />
      <path d="M18.5 15.5 19.2 18l2.3.7-2.3.7-.7 2.5-.7-2.5-2.3-.7 2.3-.7z" />
    </Icon>
  );
}
