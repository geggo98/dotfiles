export interface Doc {
  id: string;
  ownerId: string;
}

export class User {
  constructor(
    readonly id: string,
    private readonly active: boolean,
    private readonly roles: string[],
  ) {}

  isActive(): boolean {
    return this.active;
  }

  hasRole(role: string): boolean {
    return this.roles.includes(role);
  }

  ownsDocument(doc: Doc): boolean {
    return doc.ownerId === this.id;
  }
}

export function canEdit(user: User, doc: Doc): boolean {
  if (user.isActive() && (user.hasRole("admin") || user.ownsDocument(doc))) {
    return true;
  }
  return false;
}
