/**
 * The person signed in to the office.
 *
 * There is no sign-in yet: this is a stand-in so the profile menu has
 * someone to show. When Odoo login is wired up, load the user from the
 * session here and keep this shape.
 */
export interface OfficeUser {
  name: string;
  email: string;
  role: string;
}

export const currentUser: OfficeUser = {
  name: "Gabriel Kardonski",
  email: "gabriel@mansafurniture.com",
  role: "Owner, Mansa Furniture",
};

export function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}
