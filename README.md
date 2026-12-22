# LumaEast for Home Assistant

Send notes from Home Assistant to the Home screen of a TV running the [LumaEast](https://github.com/eastevan81/lg-luma) launcher: the bins, a birthday, the washing machine is done. Each note shows who sent it. All notes on the TV also appear in Home Assistant as a list, where you can delete them.

No YAML, no files to edit.

## Install

1. In HACS, open the menu › **Custom repositories**, add `https://github.com/eastevan81/lumaeast-homeassistant` as type **Integration**, then download **LumaEast**.
2. Restart Home Assistant.

## Connect your TV

1. On the TV, in LumaEast: **Settings › System › Phone & web settings › Phone link** on.
2. Home Assistant finds the TV by itself: **Settings › Devices & services** shows **LumaEast** as discovered. Click **Add**.
   Not found? **Add integration › LumaEast** and type the TV's IP address.
3. A six-digit code appears on the TV. Type it in Home Assistant. Done.

## Use it in automations

Two actions, both picked from the automation editor:

- **Notifications: Send a notification message**, with the LumaEast entity as target. *Message* is the note; *Title*, when filled in, is the sender shown under it.
- **LumaEast: Send note**, with every choice for that one note: sender, show large for a moment, how many hours it stays, keep on screen.

Defaults for both (sender name, show large, hours) are under the integration's **Configure**.

## Read and delete notes

The TV gets a to-do list, **Notes**: every note on the TV, who sent it and until when it stays. Notes written on the phone page are in it too, so anyone who can open this Home Assistant can read them.

- Delete a note, or tick it off, and it is gone on the TV too.
- In automations: **To-do list: Get items** reads the notes, **To-do list: Remove item** deletes one by its text.
- A note deleted on the TV or the phone leaves the list within 30 seconds.

This needs LumaEast 3.28.0 or newer on the TV. Older versions still take notes.

## Good to know

- The TV must be on, with LumaEast running and its phone link on. A note sent while the TV is off is not kept.
- Everything stays on your home network. Pairing hands Home Assistant its own key, which can only send, read and delete notes.
- Notes hold up to 280 characters; longer ones are shortened.
- The TV has another address? It is found again by itself, or use **Reconfigure** in the integration's menu.
- The phone link's web page asks for your name once and remembers it, so notes from people show who wrote them too.

## License

MIT
