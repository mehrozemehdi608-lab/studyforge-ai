import { createContext } from "react";

export const DemoContext = createContext(false);
export function readPreference(key: string, session = false): boolean {
  try {
    return (session ? sessionStorage : localStorage).getItem(key) === "true";
  } catch {
    return false;
  }
}
export function savePreference(key: string, value: boolean, session = false) {
  try {
    (session ? sessionStorage : localStorage).setItem(key, String(value));
  } catch {
    /* A blocked storage policy must not prevent studying. */
  }
}
