import { ImageResponse } from "next/og";
import { LogoMark } from "@/components/logo-mark";
import { connection, type NextRequest } from "next/server";

/** Link-preview card (1200×630) for X and others: the shared question, or the tagline with none. */
export async function GET(request: NextRequest) {
  await connection(); // render per request, not at build
  const q = request.nextUrl.searchParams.get("q")?.trim().slice(0, 200);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: "#08090b", color: "#f2f3f5" }}>
        <div style={{ height: 14, display: "flex",
          backgroundImage: "repeating-linear-gradient(-45deg, #ff2d2d 0 22px, #f5f5f5 22px 44px)" }} />
        <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between", padding: "56px 72px 64px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 18, fontSize: 40, fontWeight: 800, fontStyle: "italic" }}>
            <LogoMark size={56} />
            <div style={{ display: "flex" }}>
              <span>Under</span><span style={{ color: "#ff2d2d" }}>cut</span>
            </div>
          </div>
          <div style={{ display: "flex", fontSize: q && q.length > 90 ? 52 : 64, lineHeight: 1.15, fontWeight: 700 }}>
            {q ? `“${q}”` : "Was that a penalty?"}
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 26, color: "#9aa1ab" }}>
            <div style={{ width: 8, height: 28, background: "#ffd21f" }} />
            Stewards&apos; precedents · penalties · consistency · cited to FIA documents
          </div>
        </div>
      </div>
    ),
    { width: 1200, height: 630 },
  );
}
