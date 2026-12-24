import { TEXT } from "../lib/data";
const b = import.meta.env.BASE_URL.replace(/\/?$/, "/");
export const GET = () => new Response(JSON.stringify({ name: `${TEXT.bn.siteName} (${TEXT.en.siteName})`, short_name: TEXT.bn.siteName, lang: "bn", description: TEXT.bn.description, start_url: b, scope: b, display: "standalone", background_color: "#1F2F70", theme_color: "#1F2F70",
  icons: [192, 512].map((n) => ({ src: `${b}icon-${n}.png`, sizes: `${n}x${n}`, type: "image/png" })) }));
