import "./globals.css";
import type { ReactNode } from "react";
import BuildStamp from "@/components/BuildStamp";
import LogoutButton from "@/components/LogoutButton";
import { currentUser, type Role } from "@/lib/auth";
import { stamp } from "@/lib/stamp";

export const metadata = { title: "SupportTriage", description: "จัดหมวดคำขอความช่วยเหลือและร่างคำตอบ" };
export const dynamic = "force-dynamic";

const LINKS: Record<Role, Array<[string, string]>> = {
  staff: [["/submit", "ส่งข้อความ"], ["/results", "ผลการจัดหมวด"]],
  reviewer: [["/results", "ผลการจัดหมวด"], ["/report", "รายงานรายวัน"]],
  admin: [["/telemetry", "สถานะระบบ"]],
};

const ROLE_TH: Record<Role, string> = { staff: "เจ้าหน้าที่", reviewer: "หัวหน้ากะ", admin: "เจ้าหน้าที่ไอที" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const user = await currentUser().catch(() => null);
  return (
    <html lang="th">
      <body>
        <header className="topbar">
          <div className="brand">
            SupportTriage<small>จัดหมวดคำขอความช่วยเหลือ</small>
          </div>
          <nav>
            {user && LINKS[user.role].map(([href, label]) => (
              <a key={href} href={href}>
                {label}
              </a>
            ))}
          </nav>
          {user && (
            <>
              <span className="who">
                {user.username} · {ROLE_TH[user.role]}
                {user.unit ? ` · ${user.unit === "U1" ? "ทีมอีเมล (U1)" : "ทีมแชต (U2)"}` : ""}
              </span>
              <LogoutButton />
            </>
          )}
        </header>
        <main>{children}</main>
        <BuildStamp initial={stamp()} />
      </body>
    </html>
  );
}
