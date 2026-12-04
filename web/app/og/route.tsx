import { ImageResponse } from "next/og";
import { connection, type NextRequest } from "next/server";

/** Link-preview card (1200×630) for X and others: the shared question, or the tagline with none. */
export async function GET(request: NextRequest) {
  await connection(); // render per request, not at build
  const q = request.nextUrl.searchParams.get("q")?.trim().slice(0, 200);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
        padding: 72, background: "#0b2833", color: "#fbfbfb" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 36, color: "#32b8c6" }}>
          <div style={{ width: 48, height: 8, background: "#32b8c6", borderRadius: 4 }} />
          Undercut
        </div>
        <div style={{ display: "flex", fontSize: q && q.length > 90 ? 52 : 64, lineHeight: 1.2 }}>
          {q ? `“${q}”` : "Stewards' decision precedents, cited to the FIA documents"}
        </div>
        <div style={{ display: "flex", fontSize: 28, color: "#839297" }}>
          Similar incidents · penalties given · were they consistent? · 2026 season
        </div>
      </div>
    ),
    { width: 1200, height: 630 },
  );
}
