# LumaEast for Home Assistant

Send notes from Home Assistant to the Home screen of a TV running the [LumaEast](https://github.com/eastevan81/lg-luma) launcher: the bins, a birthday, the washing machine is done. Each note shows who sent it.

No YAML, no files to edit.

## Install

1. In HACS, open the menu › **Custom repositories**, add `https://github.com/eastevan81/lumaeast-homeassistant` as type **Integration**, then download **LumaEast**.
2. Restart Home Assistant.

## Connect your TV

1. On the TV, in LumaEast: **Settings › System › Phone & web settings › Phone link** on.
2. Home Assistant finds the TV by itself: **Settings › Devices & services** shows **LumaEast** as discovered. Click **Add**.
   Not found? **Add integration › LumaEast** and type the TV's address.
3. A six-digit code appears on the TV. Type it in Home Assistant. Done.

## Use it in automations

Two actions, both picked from the automation editor:

- **Notifications: Send a notification message**, with the LumaEast entity as target. *Message* is the note; *Title*, when filled in, is the sender shown under it.
- **LumaEast: Send note**, with every choice for that one note: sender, show large for a moment, how many hours it stays, keep on screen.

Defaults for both (sender name, show large, hours) are under the integration's **Configure**.

## Good to know

- The TV must be on, with LumaEast running and its phone link on. A note sent while the TV is off is not kept.
- Everything stays on your home network. Pairing hands Home Assistant its own key, which can only send notes.
- The phone link's web page asks for your name once and remembers it, so notes from people show who wrote them too.

## License

MIT
