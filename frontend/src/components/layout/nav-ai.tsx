"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Brain,
  MessageSquare,
  LineChart,
  Target,
  RefreshCw,
  FileText,
} from "lucide-react"

import {
  SidebarGroup,
  SidebarGroupLabel,
  SidebarGroupContent,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
} from "@/components/ui/sidebar"

const aiItems = [
  { title: "AI Analysis", href: "/analysis", icon: Brain },
  { title: "Sentiment", href: "/sentiment", icon: MessageSquare },
  { title: "Prediction", href: "/prediction", icon: LineChart },
  { title: "Optimization", href: "/optimization", icon: Target },
  { title: "Rebalancing", href: "/rebalancing", icon: RefreshCw },
  { title: "Documents", href: "/documents", icon: FileText },
]

export function NavAI() {
  const pathname = usePathname()

  return (
    <SidebarGroup>
      <SidebarGroupLabel>AI &amp; Analytics</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {aiItems.map((item) => {
            const isActive = pathname.startsWith(item.href)
            return (
              <SidebarMenuItem key={item.href}>
                <SidebarMenuButton
                  isActive={isActive}
                  render={<Link href={item.href} />}
                  tooltip={item.title}
                >
                  <item.icon />
                  <span>{item.title}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            )
          })}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  )
}
