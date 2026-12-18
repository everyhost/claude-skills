# Notices

## Licence

The files in this folder are released under the MIT licence. The full text is in `LICENSE`, and a copy travels inside the skill folder as `skills/shop-window/LICENSE.txt`.

Copyright (c) 2026 Raplin Ventures Ltd, trading as EveryHost.

## The Shop Window and EveryHost names

The MIT licence covers the code, the guides and the data files. It does not give anyone the right to use the names "Shop Window" or "EveryHost", or their logos. You may say truthfully that your work is based on this project. Please do not use the names or logos in a way that suggests your version comes from EveryHost or is approved by it.

"Shop Window" is used here as the name of a free, open-source check. It is not connected with any other product or service of the same or a similar name.

## The icon

`.claude-plugin/icon.png` is the Shop Window icon, shown in plugin lists. It is not released under the MIT licence: the paragraph above applies to it. Anyone who changes the skill may remove it.

## Other people's trade marks

Magento and Adobe Commerce are trade marks or registered trade marks of Adobe in the United States and other countries. Mage-OS is a project of the Mage-OS Association. Hyvä is a trade mark of its owner. Lighthouse, PageSpeed Insights, Chrome and Google are trade marks of Google LLC. ChatGPT, Claude, Perplexity and the other AI products named in the data files are trade marks of their owners. Other names are the property of their owners.

This project is independent. It is not affiliated with, endorsed by or sponsored by Adobe, Google, the Mage-OS Association or any other company named in it. Product names are used only to say what the skill works with or looks for, and none of them is part of this project's own name.

## Sources of the storefront rules

`skills/shop-window/data/storefront-rules.json` summarises facts published by Google (web.dev, Chrome for Developers and Search Central), MDN, the W3C, Adobe, OpenAI, Anthropic, Perplexity, Apple, Common Crawl and the llms.txt proposal. Each entry links to the page it came from and gives the date it was checked. The summaries are this project's own wording. Check the linked page before relying on any entry.

## Third-party code

None. The helper scripts use the Python standard library only. To measure speed, `scripts/speed.py` runs the Lighthouse command-line tool if it is already installed, or, only when the person agrees, asks Google's PageSpeed Insights. Neither is included, and the skill never installs anything.
