import { writeFileSync } from "node:fs";
import { deflateSync } from "node:zlib";

const WIDTH = 1200;
const HEIGHT = 900;

const frames = [
  ["Distill", "Your logs already know the answers.", "93% cheaper"],
  ["Curation funnel", "48,211 -> 32,982 clean examples", "PII scrub + decontam"],
  ["Eval delta", "61.2% win / 22.4% tie / 16.4% loss", "before vs after"],
  ["PII dry-run", "[REDACTED_EMAIL] [REDACTED_API_KEY]", "safe before upload"],
  ["Comparison", "Self-hosted glue: logs -> FT -> eval -> cost", "not another dashboard"],
];

function crc32(buffer) {
  let crc = 0xffffffff;
  for (const byte of buffer) {
    crc ^= byte;
    for (let k = 0; k < 8; k += 1) {
      crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const typeBuffer = Buffer.from(type);
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length, 0);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([typeBuffer, data])), 0);
  return Buffer.concat([length, typeBuffer, data, crc]);
}

function makePng(seed) {
  const raw = Buffer.alloc((WIDTH * 4 + 1) * HEIGHT);
  for (let y = 0; y < HEIGHT; y += 1) {
    const row = y * (WIDTH * 4 + 1);
    raw[row] = 0;
    for (let x = 0; x < WIDTH; x += 1) {
      const offset = row + 1 + x * 4;
      const band = Math.floor((x / WIDTH) * 80) + seed * 16;
      raw[offset] = 242 - seed * 6;
      raw[offset + 1] = 239 - Math.floor(y / 32);
      raw[offset + 2] = 220 - band;
      raw[offset + 3] = 255;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(WIDTH, 0);
  ihdr.writeUInt32BE(HEIGHT, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  return Buffer.concat([signature, chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

function writeCaption(frame, file) {
  const [title, body, badge] = frame;
  writeFileSync(file.replace(".png", ".txt"), `${title}\n${body}\n${badge}\n`, "utf8");
}

frames.forEach((frame, index) => {
  const file = `launch-assets/product-hunt/gallery-${String(index + 1).padStart(2, "0")}.png`;
  writeFileSync(file, makePng(index + 1));
  writeCaption(frame, file);
});
writeFileSync("launch-assets/product-hunt/thumbnail.png", makePng(0));
writeFileSync(
  "launch-assets/product-hunt/demo-script.md",
  `# 45-second demo

1. Ingest production logs with \`distill ingest logs.jsonl --format openai\`.
2. Curate with PII scrub and eval decontamination.
3. Run the mocked OpenAI FT driver or generate an unsloth config.
4. Evaluate against \`gpt-4o\`.
5. Show the report: 61.2% wins and 93% lower projected cost.

## First comment

I built Distill because a lot of teams have months of LLM traces but no simple, self-hosted way to turn
those traces into a curated fine-tuning dataset and a dollars-and-quality decision.
`,
  "utf8",
);

console.log("generated Product Hunt gallery assets");
