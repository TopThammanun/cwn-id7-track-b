import SubmitForm from "@/components/SubmitForm";
import { requirePage } from "@/lib/auth";

export const dynamic = "force-dynamic";

export default async function SubmitPage() {
  const user = await requirePage(["staff"]);
  return (
    <>
      <h1>ส่งข้อความลูกค้า · {user.unit === "U1" ? "ทีมอีเมล (U1)" : "ทีมแชต (U2)"}</h1>
      <div className="card">
        <SubmitForm />
        <p className="hint">
          ชุดละ 1–30 ข้อความ · ข้อความละ 1–500 ตัวอักษร ห้ามมีบรรทัดว่าง · ชุดด่วน (ลูกค้ารอสาย) ไม่เกิน 5 ข้อความ ·
          ถ้ามีข้อความใดผิดเงื่อนไข ระบบปฏิเสธทั้งชุด
        </p>
      </div>
    </>
  );
}
