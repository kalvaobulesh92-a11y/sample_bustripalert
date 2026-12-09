import { describe, expect, it } from "vitest";
import api, { getErrorMessage } from "./api.js";

describe("API client environment configuration", () => {
  it("adds the existing API prefix to the configured backend origin", () => {
    expect(api.defaults.baseURL).toBe("http://127.0.0.1:8000/api/v1");
  });

  it("preserves backend validation details", () => {
    expect(getErrorMessage({
      response: { status: 400, data: { email: ["This email is already in use."] } },
    })).toBe("This email is already in use.");
  });

  it("distinguishes authentication and permission failures", () => {
    expect(getErrorMessage({ response: { status: 401, data: {} } })).toMatch(/username and password/);
    expect(getErrorMessage({ response: { status: 403, data: {} } })).toMatch(/permission/);
    expect(getErrorMessage({ response: { status: 404, data: {} } })).toMatch(/endpoint was not found/);
  });

  it("does not expose server error details and gives useful network guidance", () => {
    expect(getErrorMessage({
      response: { status: 500, data: { detail: "Traceback: secret internal failure" } },
    })).toMatch(/temporarily unavailable/);
    expect(getErrorMessage({ code: "ERR_NETWORK", message: "Network Error" })).toMatch(/CORS/);
  });
});
