import { icon } from "../lib/share";
export const GET = () => new Response(icon(192), { headers: { "content-type": "image/png" } });
