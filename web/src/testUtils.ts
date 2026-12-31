import type { ReactElement } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

/** The scope chip's popover (world, books, spoiler limit), opened if it is not already. */
export async function scopeMenu() {
  if (!screen.queryByRole("dialog", { name: /Dünya, kitaplar ve spoiler sınırı/ }))
    await userEvent.click(await screen.findByRole("button", { name: /Dünya, kitaplar ve spoiler sınırı/ }));
  return screen.findByRole("dialog", { name: /Dünya, kitaplar ve spoiler sınırı/ });
}
export const worldSelect = async () => { await scopeMenu(); return screen.findByRole("combobox", { name: "Dünya" }); };

/** Focuses a field and types text into it as one change event. `userEvent.type` presses every key, and each press costs a render and
 *  a pointer and style check: use it only where the key presses are the point. */
export const typeInto = (el: HTMLElement, text: string) => { act(() => el.focus()); fireEvent.change(el, { target: { value: (el as HTMLInputElement).value + text } }); };

/** Renders the app and waits, as a person would, until it has opened its library. */
export async function renderOpened(app: ReactElement) {
  const view = render(app);
  await waitFor(() => { if (document.querySelector(".loading.screen")) throw new Error("still opening"); });
  return view;
}
