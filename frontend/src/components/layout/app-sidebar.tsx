"use client"

import {
  Sidebar,
  SidebarContent,
  SidebarHeader,
  SidebarFooter,
} from "@/components/ui/sidebar"
import { NavMain } from "@/components/layout/nav-main"
import { NavAI } from "@/components/layout/nav-ai"
import { NavUser } from "@/components/layout/nav-user"

export function AppSidebar() {
  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <div className="flex items-center gap-2 px-2 py-1">
          <div className="flex aspect-square size-6 items-center justify-center rounded-md bg-primary text-primary-foreground text-xs font-bold shrink-0">
            F
          </div>
          <span className="truncate text-xs font-semibold text-sidebar-foreground group-data-[collapsible=icon]:hidden">
            Financial Intelligence Lab
          </span>
        </div>
      </SidebarHeader>

      <SidebarContent>
        <NavMain />
        <NavAI />
      </SidebarContent>

      <SidebarFooter>
        <NavUser />
      </SidebarFooter>
    </Sidebar>
  )
}
