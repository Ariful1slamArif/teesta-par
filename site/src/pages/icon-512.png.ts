import { icon } from "../lib/share";
export const GET = () => new Response(icon(512), { headers: { "content-type": "image/png" } });
