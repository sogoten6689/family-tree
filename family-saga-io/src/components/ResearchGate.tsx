import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { RESEARCH_START, isResearchPath, researchMode } from "@/config/researchMode";

/** Chế độ nghiên cứu: trang đã đóng chuyển về trang chủ nghiên cứu. Tắt chế độ thì không làm gì. */
export const ResearchGate = ({ children }: { children: ReactNode }) => {
  const { pathname } = useLocation();
  if (researchMode() && !isResearchPath(pathname)) return <Navigate to={RESEARCH_START} replace />;
  return <>{children}</>;
};
