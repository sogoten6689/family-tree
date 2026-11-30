import { createContext, useContext, useEffect, type ReactNode } from "react";

/** Nội dung một trang muốn đặt vào sidebar của layout (chế độ nghiên cứu). */
export interface SidebarSlot {
  /** Dòng nhỏ dưới tên web, ví dụ tên bộ đang mở. */
  subtitle?: ReactNode;
  /** Khối nằm dưới menu, ví dụ danh sách trang. */
  extra?: ReactNode;
}

export const SidebarSlotContext = createContext<(slot: SidebarSlot | null) => void>(() => {});

/** Trang gọi hook này để đưa nội dung vào sidebar; rời trang thì tự dọn. */
export function useSidebarSlot(slot: SidebarSlot, deps: unknown[]): void {
  const set = useContext(SidebarSlotContext);
  useEffect(() => {
    set(slot);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => () => set(null), [set]);
}
