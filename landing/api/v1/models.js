import { FREE_MODELS } from "../../lib/starter.js";

export const config = {
  runtime: "edge",
};

export default async function handler() {
  return new Response(
    JSON.stringify({
      object: "list",
      data: FREE_MODELS.map((id) => ({ id, name: `${id} (Free Starter)` })),
    }),
    {
      status: 200,
      headers: {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
      },
    }
  );
}
