# SocialKit MCP workflows for LinkedIn, Threads, Instagram and Facebook

Use this guide to find a social media task and see how an AI agent can perform it through SocialKit. The catalog covers LinkedIn, Threads, Instagram and Facebook. X (Twitter) supports text publishing and scheduling through a connected account. [X and other publishing account requirements](../README.md#platform-setup)

## Find an operation through MCP

Ask the agent to call `list_social_capabilities` with a platform and a keyword, such as `{"platform":"instagram","query":"poll"}`. In a plugin, the tool is `social_list_social_capabilities`. The result includes an operation ID, supported surfaces and any dedicated tools. For instance, `instagram.stories.stickers` leads to the Story editor on a signed-in device. A retired entry includes the reason and has no available surfaces.

For an interactive operation, open the returned ID with `open_social_operation`, then use `inspect_social_operation` to see which controls your account can access. Features vary by region, account type, app version and device. [Browser and Appium device setup](../README.md#interactive-web-and-mobile-operations) · [MCP tool reference](../README.md#agent-tools)

## Contents

- [LinkedIn profiles, posts and job search](#linkedin)
- [Threads publishing, search and insights](#threads)
- [Instagram Reels, Stories and comments](#instagram)
- [Facebook Pages, Groups and Marketplace](#facebook)
- [Compare MCP tools by task](#quick-comparison)

## LinkedIn

For a connected member, use `create_linkedin_draft` to post text, share an article link, attach a JPEG or PNG, or reshare a post. For LinkedIn job search, saved jobs, profiles and inbox workflows, the optional workspace also offers dedicated browser tools. [LinkedIn workspace setup](../README.md#linkedin-browser-workspace)

### Profile

- Create and edit a profile: photo, banner, headline, about, experience, education, licenses, projects, skills, languages, certifications, honors
- Custom URL, Open-to-Work badge, services page, verified badge
- Give and receive recommendations, endorse skills
- See who viewed your profile (limited without Premium)

### Network

- Send, accept or ignore connection invites (with a note)
- Follow people and companies without connecting, unfollow, remove, block
- Mutual connections, contact sync, people-you-may-know suggestions

### Content

- Post text, images, multi-image, video, documents/carousels, polls
- Write articles and newsletters
- Create in-person or online events and set up LinkedIn Live with a streaming partner. LinkedIn retired native audio events. [LinkedIn Help](https://www.linkedin.com/help/linkedin/answer/a7144422)
- Repost (share with your thoughts), quote in comments
- Edit and delete your posts and comments, pin comments
- React (like, celebrate, support, love, insightful, funny), comment, reply
- Save posts, send a post in a message, follow hashtags and topics
- Schedule posts through Pages tools or third-party tools

### Messaging

- 1:1 and group chat, InMail (Premium), message requests, voice notes, attachments
- Archive, search, mute and delete conversations, AI-drafted replies

### Search

- People, jobs, companies, schools, posts, groups, events, courses, articles

### Jobs and career

- Search with filters (location, experience, salary, remote), job alerts
- Save jobs, apply with Easy Apply or an external URL, upload resumes
- Interview prep, salary insights, job tracker
- Recruiter tools: post jobs, manage applicants, message candidates

### Communities and knowledge

- Groups: join, post, comment, rich-media group experience
- Follow companies and Pages; admin Page posting and analytics
- LinkedIn Learning courses and certificates

### Creator, business and money

- Creator analytics (followers, impressions), Advice Sessions for verified experts
- Company Page analytics, ads through Campaign Manager
- Premium subscriptions, hiring tools

### Settings

Privacy, visibility, data download, notifications, account deactivation.

## Threads

Use `create_draft` for text or a hosted image and `create_meta_media_draft` for video or carousels. With the corresponding app permissions, `search_threads_posts` searches public posts and `get_threads_insights` reads profile or post metrics. [Threads access and tool reference](../README.md#agent-tools)

### Posting

- Text posts (about 500 characters), links, photos (multiple), video, carousels
- Quote posts, reposts, edit and delete, drafts, pinned posts
- Topic tags, cashtags, music where available
- Cross-post to and from Instagram

### Engagement

- Like, reply, repost, quote, share/send, save/bookmark
- Reply controls, approve replies before they appear, hidden words, ghost posts (visible briefly)
- Follow/unfollow, mute, block, restrict

### Feeds and discovery

- For You, Following, custom feeds, trends, activity feed
- Search with advanced filters (date range, community, post type, profile, exact match)
- Communities with discovery and suggestions
- Fediverse (ActivityPub) opt-in sharing

### Messaging

- Direct and group DMs, message requests, text attachments up to 10,000 characters, media

### Profiles and extras

- Bio, links, followers/following, verification through Meta Verified
- Professional accounts with Insights (reach, engagement, followers)
- Ads on Threads
- Apps: iOS, Android, web, iPad
- Privacy: private profile, notification controls, deactivate or delete

## Instagram

A connected professional account can publish feed images, carousels and Reels. Eligible business accounts can publish finished Story media. To add an interactive sticker, search for `instagram.stories.stickers` and use the Story editor. [Instagram account and media requirements](../README.md#platform-setup)

### Content

- Feed photo and video posts, carousels, Reels
- Stories (24 hours), Highlights, Close Friends stories
- Live broadcasts. Instagram retired product tagging during Live Shopping. [Instagram for Business](https://business.facebook.com/business/news/instagram/instagram-live-shopping-reach-customers)
- Editing: filters, crop, text, alt text, collaborators, location, tags, music
- Drafts, archive, pin to profile, delete
- Schedule posts (professional accounts), cross-post to Facebook and Threads

### Reels

- Record or upload, templates, remix, trending audio, effects, text and stickers, captions, insights

### Stories tools

- Stickers: poll, quiz, questions, countdown, link, music, location, mentions, emoji slider
- Drawings, text styles, story replies, highlights, archive

### Engagement

- Like, comment (threaded replies), share, save, repost, tag, mention
- Follow/unfollow, mute, restrict, block, report, hide a story from someone

### Messaging

- DMs: text, photos, voice notes, vanish mode, disappearing messages, reactions, replies, pinned chats
- Group chats, message requests, Close Friends
- Broadcast channels, Notes and Instants ephemeral camera messages. Instagram removed Notes attached to feed posts and Reels. [Instagram announcement](https://www.instagram.com/reel/DHqWmG4SDgr/)
- AI chat features where available

### Discovery and shopping

- Explore page, search (people, hashtags, keywords, audio, places, Reels)
- Shopping: product tags, shops, checkout where available, creator shops
- Fundraisers and QR codes. Instagram retired Guides. [Guides retirement](https://www.socialmediatoday.com/news/instagrams-retiring-guides-posting-option-next-month/699984/)

### Professional and creator tools

- Professional account, Insights (reach, engagement, followers, best times)
- Ads and boosted posts, branded content, affiliate tools
- Edits app for video editing
- Avatar and avatar stickers

### Privacy

Private account, activity status, comment filters, hidden words, story audience, time limits, supervised accounts.

## Facebook

Connect a Facebook Page to publish or schedule text and photo posts through the Pages API. For personal profiles, Groups, Messenger and Marketplace, search the catalog and use a signed-in web or mobile session. [Facebook Page OAuth setup](../README.md#platform-setup)

### Feed and posting

- Status updates: text, background colors, photos, video, Reels, Stories, Live, links, polls, check-ins, feelings/activities, music where available, fundraisers
- Reactions: like, love, care, haha, wow, sad, angry
- Comment (text, GIF, images, stickers, replies, pin), share (now, with thoughts, to a group/Page/DM), save, hide, snooze, unfollow

### Friends and following

- Friend requests, accept or ignore, unfriend, follow, close friends/acquaintances/restricted lists
- Pokes where available, birthdays, memories

### Media

- Photo albums, videos, Reels, Stories, Live, Watch, Gaming streams

### Messenger

- 1:1 and group chats, voice and video calls, end-to-end encryption by default, disappearing messages
- Stickers, GIFs, reactions, replies, pinned messages, message requests, Meta AI

### Communities

- Groups: create or join, post, polls, files, events, admin tools, learning units
- Pages: create and manage, post as the Page, roles, inbox, insights, shop, appointments, ads, reviews and recommendations
- Events: create, invite, RSVP, online or offline
- Marketplace: buy and sell, listings, local pickup, shipping, offers, saved items, search
- Dating (where available), Fundraisers, Saved, Bookmarks, Nearby

### Search and discovery

- Search people, Pages, Groups, Marketplace, Events, posts
- Feeds, Notifications, Watch, Gaming

### Business and monetization

- Ads Manager, boosted posts, shops, creator monetization (bonus programs, subscriptions)
- Professional mode for creators, Page jobs where available

### AI and privacy

- Meta AI assistant, AI image creation and editing
- Algorithm controls: "Your algorithm" topic management
- Privacy settings, activity log, data download, legacy contact, deactivation or deletion

## Quick comparison

| What you want to do | Where it works | How to start in SocialKit |
| --- | --- | --- |
| Draft or schedule a text post | LinkedIn member, Facebook Page, Threads profile, X account | `create_draft`, then `publish_post` or `schedule_post` after review. Check the destination with `get_post`. |
| Publish a carousel or video | Instagram professional account or Threads profile | `create_meta_media_draft` with public HTTPS media URLs. Instagram also supports Reels and eligible business account Stories. |
| Share an article link or reshare a post | LinkedIn member | `create_linkedin_draft` with `article_url` or `reshare_urn`. Search `linkedin.content.article` to open the long-form article editor. |
| Read or moderate comments | Instagram and Threads | `list_meta_comments` and `set_meta_comment_visibility`. Use `reply_to_instagram_comment` for Instagram replies. |
| Find public posts or read engagement metrics | Threads | `search_threads_posts` or `get_threads_insights` with the appropriate access. |
| Find a job, add a Story poll or browse Marketplace | LinkedIn, Instagram or Facebook | Search the catalog for `linkedin.jobs.search`, `instagram.stories.stickers` or `facebook.marketplace.search`. Use a listed surface or dedicated tool. |

For the complete set of searchable IDs and descriptions, see the [operation catalog source](../social_capabilities.toml).
