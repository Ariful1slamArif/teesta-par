import { unions, type Union } from "../../../lib/data";
import { picture } from "../../../lib/share";
export const getStaticPaths = () => [{ params: { id: "home" }, props: {} }, ...unions.map((u) => ({ params: { id: u.id }, props: { u } }))];
export const GET = ({ props }: { props: { u?: Union } }) => new Response(picture("bn", props.u), { headers: { "content-type": "image/svg+xml" } });
