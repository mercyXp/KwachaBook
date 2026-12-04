import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef<HTMLInputElement, React.ComponentProps<"input">>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "flex h-11 w-full rounded-xl border border-line bg-black px-3 text-sm text-paper outline-none placeholder:text-zinc-500 focus:border-magenta",
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.ComponentProps<"textarea">>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "flex min-h-24 w-full rounded-xl border border-line bg-black px-3 py-2 text-sm text-paper outline-none placeholder:text-zinc-500 focus:border-magenta",
        className,
      )}
      {...props}
    />
  ),
);
Textarea.displayName = "Textarea";
