import { ImageResponse } from "next/og";
import { LogoMark } from "@/components/logo-mark";
import { connection, type NextRequest } from "next/server";

/** Link-preview card (1200×630) for X and others: the shared question, or the tagline with none.
 * Everything sits centred in a 560 px column: chat apps crop the card to about a square around its centre. */
export async function GET(request: NextRequest) {
  await connection(); // render per request, not at build
  const full = request.nextUrl.searchParams.get("q")?.trim();
  const q = full && full.length > 120 ? `${full.slice(0, 119).trimEnd()}…` : full;
  const size = !q ? 64 : q.length <= 50 ? 56 : q.length <= 90 ? 46 : 38;
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: "#08090b", color: "#f2f3f5" }}>
        <div style={{ height: 14, display: "flex",
          backgroundImage: "repeating-linear-gradient(-45deg, #ff2d2d 0 22px, #f5f5f5 22px 44px)" }} />
        <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "space-between", padding: "44px 0 48px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 40, fontWeight: 800, fontStyle: "italic" }}>
            <LogoMark size={52} />
            <div style={{ display: "flex" }}>
              <span>Under</span><span style={{ color: "#ff2d2d" }}>cut</span>
            </div>
          </div>
          <div style={{ display: "flex", width: 560, justifyContent: "center", textAlign: "center", fontSize: size, lineHeight: 1.15, fontWeight: 700 }}>
            {q ? `“${q}”` : "Was that a penalty?"}
          </div>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14, width: 560, fontSize: 24, color: "#9aa1ab", textAlign: "center" }}>
            <div style={{ width: 48, height: 6, background: "#ffd21f" }} />
            Stewards&apos; precedents, penalties and consistency, cited to FIA documents
          </div>
        </div>
      </div>
    ),
    { width: 1200, height: 630 },
  );
}
