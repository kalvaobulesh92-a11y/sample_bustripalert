import { describe, expect, it } from "vitest";
import api from "./api.js";

describe("API client environment configuration", () => {
  it("adds the existing API prefix to the configured backend origin", () => {
    expect(api.defaults.baseURL).toBe("http://127.0.0.1:8000/api/v1");
  });
});
