export const config = {
  runtime: "edge",
};

const FREE_MODELS = [
  { id: "openrouter/free", name: "openrouter/free (Free Starter)" },
  {
    id: "google/gemma-4-31b-it:free",
    name: "google/gemma-4-31b-it:free (Free Starter)",
  },
  {
    id: "google/gemma-4-26b-a4b-it:free",
    name: "google/gemma-4-26b-a4b-it:free (Free Starter)",
  },
  {
    id: "nvidia/nemotron-3.5-lightning:free",
    name: "nvidia/nemotron-3.5-lightning:free (Free Starter)",
  },
  {
    id: "nvidia/nemotron-3-ultra-550b-a55b:free",
    name: "nvidia/nemotron-3-ultra-550b-a55b:free (Free Starter)",
  },
  {
    id: "cohere/north-mini-code:free",
    name: "cohere/north-mini-code:free (Free Starter)",
  },
];

export default async function handler() {
  return new Response(
    JSON.stringify({
      object: "list",
      data: FREE_MODELS,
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
