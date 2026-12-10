import { Icon, type IconProps } from "@chakra-ui/react";

import { baseIconProps } from "./base";

export function QuestionIcon(props: IconProps) {
  return (
    <Icon {...baseIconProps} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M9.6 9.4a2.5 2.5 0 1 1 3.6 2.2c-.8.5-1.2 1-1.2 1.8v.3" />
      <path d="M12 16.6h.01" />
    </Icon>
  );
}
