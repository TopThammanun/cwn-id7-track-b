import ResultsTable from "@/components/ResultsTable";
import { requirePage } from "@/lib/auth";
import { listItems } from "@/lib/items";

export const dynamic = "force-dynamic";

export default async function ResultsPage() {
  const user = await requirePage(["staff", "reviewer"]);
  const items = await listItems(user);
  return (
    <>
      <h1>ผลการจัดหมวด {user.role === "reviewer" ? "· ทุกทีม" : user.unit === "U1" ? "· ทีมอีเมล (U1)" : "· ทีมแชต (U2)"}</h1>
      <ResultsTable initial={items} canOverride={user.role === "reviewer"} />
    </>
  );
}
