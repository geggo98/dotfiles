import { describe, expect, it } from "vitest";
import { canEdit, User } from "./canEdit";

const doc = { id: "doc-1", ownerId: "alice" };

describe("canEdit", () => {
  it("lets an active admin edit", () => {
    expect(canEdit(new User("bob", true, ["admin"]), doc)).toBe(true);
  });

  it("denies an inactive admin", () => {
    expect(canEdit(new User("bob", false, ["admin"]), doc)).toBe(false);
  });
});
