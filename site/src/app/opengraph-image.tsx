import { readFile } from "node:fs/promises";
import { join } from "node:path";

import { ImageResponse } from "next/og";

import { projectData } from "@/lib/project-data";

export const alt =
  "The Settlement Gap: why completed payments go unreconciled, and the workbench that finds them";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const dynamic = "force-static";

export default async function OpenGraphImage() {
  const [photo, display] = await Promise.all([
    readFile(join(process.cwd(), "src/app/og-bundle.jpg"), "base64"),
    readFile(join(process.cwd(), "node_modules/@fontsource/faculty-glyphic/files/faculty-glyphic-latin-400-normal.woff")),
  ]);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", position: "relative", background: "#14161D", color: "#ECEDE9", fontFamily: "Faculty Glyphic" }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`data:image/jpeg;base64,${photo}`} width={1200} height={630} alt="" style={{ position: "absolute", top: 0, left: 0 }} />
        <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", padding: "52px 68px", width: 640 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
            <svg width="76" height="76" viewBox="0 0 64 64">
              <path d="M4.16 29A28 28 0 0 1 59.84 29H48V16H39V29Z" fill="#ECEDE9" />
              <path d="M59.84 35A28 28 0 0 1 4.16 35H16V48H25V35Z" fill="#CFA06A" />
            </svg>
            <div style={{ display: "flex", fontSize: 84, lineHeight: 1 }}>The Settlement Gap</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
            <div style={{ display: "flex", fontSize: 32, lineHeight: 1.35 }}>Every payment has two halves. This is a search for the ones that don&apos;t fit.</div>
            <div style={{ display: "flex", fontSize: 21, color: "#A3A8B3" }}>{`${projectData.dataset.label}, ${projectData.dataset.version}`}</div>
          </div>
        </div>
      </div>
    ),
    { ...size, fonts: [{ name: "Faculty Glyphic", data: display, weight: 400, style: "normal" }] },
  );
}
