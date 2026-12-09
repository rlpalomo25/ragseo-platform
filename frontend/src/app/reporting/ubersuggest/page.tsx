import { redirect } from "next/navigation";

// Ubersuggest was replaced by DataForSEO; keep old links working.
export default function UbersuggestReportPage() {
  redirect("/reporting/dataforseo");
}
