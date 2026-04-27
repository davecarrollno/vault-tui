# Vault-tui - A Terminal User Interface Client for Vault

The vault-tui utility is a full-featured terminal user interface client for Vault that is an alternative
to the vault-cli and allows for easy daily management of the most common Vault client tasks
without having to remember or look up various cli commands. In addition the visibility it provides allows for a more powerful experience managing Vault secrets. One can perform an unlimited number of Vault interactions in one vault-tui session whereas commands are typically sent one at a time using vault-cli. Current features include:

* Browse: Using your keyboard arrow keys you can easily browse the Vault secret tree, descending
    paths and exposing secrets. The navigation highlighting, current path display, history, and
    interface hints all make browsing easy and responsive.

* Search: Using the indexed search allows one to easily locate paths and secret by keyword and is lightning fast. The selectable results allow for quick access to any secret across any mounts configured.

* Add a secret: Navigate down a path to where you want to add a secret. Enter the name of the new secret, enter or paste valid json into the edit screen and save. Your secret will be saved in a clean easy to read json format.

* Edit a secret: Need to make a quick change to an existing Vault secret? Use the browse or search feature to locate the secret. Enter edit mode, navigate the secret content using arrow keys and make your edits. Save the change and it is written to Vault.

* Write or export a secret to your laptop either as a backup before editing/deleting or to work on offline.

* Delete a secret: Keep Vault clean in an easy and efficient manner and reduce potential for errors.

* Roll back a secret. Under KVv2 mounts you can roll back a recently deleted or edited secret.

* Integrated help: From just about any screen hit the 'h' key for a help pop-up. There you will find a full reference for vault-tui with helpful information.

* Examine your current token: Check your current token to view expiration date or policy.

## Table of Contents

* [Starting vault-tui and Authentication](#starting-vault-tui-and-authentication)
* [Help](#help)
* [Search Indexing](#search-indexing)
* [Interface and Navigation](#interface-and-navigation)
* [View Mode](#view-mode-for-secrets)
* [Write or Export Secret](#write-or-export-a-secret)
* [Edit Mode](#edit-mode-for-secrets)
* [Adding a Secret](#adding-a-secret)
* [Delete a Secret](#delete-a-secret)
* [Roll back a Secret](#rollback-secret)
* [Display Token Info](#display-token-info)
* [Run as SuperUser Option](#run-as-superuser-option)
* [Show Vault Policy Groups](#show-vault-policy-groups)

### Starting vault-tui and Authentication

Vault-tui runs in a container to standardize terminal experience and provide consistency as much as possible. Because Vault requires authentication there are a few options available to you. At the base of this directory is a config.json file. Here you can define one or more of your Vault instance addresses as well as one or more mounts you work with on each Vault instance. You should also set your VAULT_ADDR and VAULT_TOKEN env vars prior to running vault-tui. Clone this repo and run the following command to pull the latest image and run:

```
docker compose run --rm vault-tui 
```

Here is a helpful shortcut you can use if you find using vault-tui is handy. Add something like the following to your ~/.zshrc file as an alias:

```
# Vault-Tui shortcut
alias vtui='cd ~/Development/git/vault-tui; docker compose run --rm vault-tui'
```

Where, I have the vault-tui repo cloned in ~/Development/git/vault-tui.  Now I just type vtui to start it up from any terminal.

On start up a run-time configuration screen will appear allowing you to select features. The mounts and addresses are read from config.json.
<img src=images/configure.jpg>

These features are explained as follows:

* Enable Vault Search: Vault search is a powerful feature of Vault-Tui that will recursively index all paths and keys across mounts allowing you to locate any key by keyword. This search functionality comes at a small price which is Vault-Tui indexes Vault and caches the results in memory. This happens in series of threads so does not slow you down from browsing but will throw API calls against the Vault instance so if you do not need search you can optionally leave this unchecked. Enabling search will read which mount or both you enable in order to index one, the other or both.
* Enable Secrets Mount: The Secrets mount is where we store the most common Vault data you might use daily. In my example I have a secret and helm mount that I use and I am selecting to work only with the secret mount.
* The next options include the Vault instance/environment to select. These are read from config.json at startup. So be sure to define a list of instances there.
* You can choose an alternate color theme if you find it easier to read - examples are below.
* If you are a Vault Admin select the 'Run as vault-superuser account' option to work with Vault as a super-user. (Note in my case I am using OKTA for auth and we have a group that defines our admins. This may not apply to you)

The options you check and run with will be saved and pre-checked the next time you run vault-tui. This allows you to select a color theme you like, mount(s) and environment, save those and launch faster each time. These are persisted to a docker volume under vault-tui.

Color Themes:

<img src=images/white_black.jpg width=500>

<img src=images/yellow_black.jpg width=500>

<img src=images/red_black.jpg width=500>

Once you have selected your features hit enter to start up Vault-Tui.

<img src=images/auth.jpg>

Complete the authentication process and you will be presented with the Vault Browse screen showing the top level secret listing. Vault-Tui will store your token locally in a Docker volume and reference that until it expires. If it expires or a token is not found for the Vault instance you wish to work with you will be prompted to authenticate.

### Help

From just about any screen help is available. Press the 'h' key and a pop-up will appear which displays helpful hints and how-to information. Press the left arrow to close the pop-up and return to the Browse screen. The help screen is scrollable using your up/down arrow keys.

<img src=images/help.jpg>

### Interface and Navigation

Vault-tui has a simple interface. The top header acts as a status bar. From left to right on the bar you will find:

<img src=images/header.png>

* The current mode you are using. This is Browse, Search, Edit, Add or Help.
* The Vault environment you are using. This is typically the address you specified.
* The role your account is bound to. This is defined by your policy.
* Vault indexing status. This may read Indexing, Index Completed or Indexing Disabled depending upon how vault-tui was started.

The footer acts as a hints display reminding the user of various reserved keys that map to actions. Here are what some of these include:

<img src=images/footer.jpg>

* arrow keys navigate around Vault. The right arrow will also act as select while the left arrow key backs up in history climbing back the path browsed, in reverse. The left arrow key also acts as an exit function from some screens such as help.
* The 'enter' key selects items.
* The 'm' key will return you to the top level mounts so you can select a different mount to browse.
* The 's' key will bring up the Search screen from just about any other screen view.
* The 'a' key will bring up the add a secret screen. See the section below for how to add a new secret.
* The 'e' key, when struck while viewing a secret, will bring up an in-line editor allowing you to edit that Vault key and write it back to Vault.
* The 'w' key will write or export a secret to your laptop.
* From just about any screen hitting the 'h' key will bring up the help.
* The 't' key will display your token metadata.
* From many screens hitting the 'q' key will end your vault-tui session and quit.
* While viewing lists of secrets you will find in some cases very long lists such as at the top level. If you hit the y key then the first letter of any secret you want to jump to, you will be dropped to that area of the list, avoiding long scrolling.

The main body is where you will find secret listings, view secrets, edit, add or perform other actions. Notice when in browse mode the cursor and selection highlights as you scroll. You may also scroll upward and wrap so that you go from a's to z's quickly. You can also hit the y key followed by the first letter of any secret to jump to that section. If I hit y then hit the letter p, I'll be jumped ahead to the secrets beginning with the letter p.

<img src=images/browse_highlight.jpg>

By the way, if you are browsing the secret tree and encounter a secret or path that disallows you by policy you will be presented with an auth warning. In this next screenshot I am in the playground environment illustrating this concept:

<img src=images/denied.jpg>

### Search Indexing

In order to efficiently search Vault the many paths and secrets need to be indexed. This is accomplished using an indexer that threads out behind the scenes. The index is stored in memory and available to search during the duration of your session. During indexing you will see a flashing status in the status header indicating indexing is still being performed. Once indexing has completed that status will change to read Indexing Complete. At this point you can use the search functionality.

If you start up vault-tui before indexing has completed you will see a note asking you to wait for the search box to appear. Once indexing completes that search box will appear automatically and you can then search. For example:

<img src=images/search.jpg>
Above I am searching for all secrets containing the keyword terraform. Upon pressing enter I am immediately presented with the results which are scrollable and selectable, like so:

<img src=images/search_results.jpg>

Scroll using your up/down arrow keys to the result you are looking for and press enter to select and be taken to that key.

To search again, press the 's' key.

### View Mode for Secrets

While browsing secret paths you can traverse those paths until you end up at the secret you are looking for. Selecting that will bring up a view mode of that secret, displayed in json format. This is a scrollable screen so you can use your arrow keys to locate a field you are interested in, perhaps to copy. When done, hit the left arrow key to climb back up the path as you browse. Notice your history is reflected in the path shown on the screen as you move about.

Here I am viewing a secret named "_davefault_"

<img src=images/secret_view.jpg>
Notice the path which shows "Viewing" and the full path to my secret name. I can hit my left arrow key to leave this screen when done. From this view screen there are also options available such as exporting the secret or editing the secret. See the next sections.

### Write or Export a Secret

Once you navigate down a path to a secret and are in view mode you can strike the 'w' key to write or export that secret to your laptop. The secret will be written to /tmp/vault-tui/ on your Mac. There are a few cases where you may wish to do this. First you may want to create a quick back up of the secret prior to making an edit or perhaps you want to edit the secret offline and test the JSON before updating it in Vault. If the secret contains a keyfile, such as with a GCP service account, the file will be cleaned up before downloading removing carriage returns. In this next screenshot I am viewing a secret, secret/davetest/test/_davefault_ and have struck the 'w' key to write it out. You can see the pop-up confirming this. When ready I hit my left arrow key twice to return.

<img src=images/write_secret.jpg>
If we then examine /tmp/vault-tui/ on my laptop we see the davefault secret listed and see that it is valid json.

<img src=images/tmp_secret.jpg>

### Edit Mode for Secrets

Hint: see the section above on Writing or Exporting a Secret prior to using edit.

As you browse to a specific secret and find yourself viewing that secret in view mode, you can edit that secret by hitting the 'e' key. This will bring up an in-line editor and load your secret therein. You can use the arrow keys to navigate around and delete to remove any characters, replacing those as you wish. You can add keys and values, replace or remove from edit mode. When satisfied hit ctrl-x to save and write your secret back to Vault. If your changes are valid json they will be written immediately. If you have an error in your json the secret will not be written to Vault and be rejected with an error message. You can hit the left arrow key to return to the editor where you can try again or ctrl-c to exit.

Here I am editing a secret, changing the DB_PORT value. Notice the screen has changed in color and now displays hints reminding you to write your changes using ctrl-x or cancel using ctrl-c or escape.

<img src=images/secret_edit.jpg>

### Adding a Secret

Adding a new secret to Vault is easy with vault-tui. First, navigate the secret path to where you want the new secret to reside. For example if I want my new secret named "new_secret" and have it under secret/davetest/dev-gke/ I will use my arrow keys to navigate to secret/davetest/dev-gke/ like so:

<img src=images/add_secret_a.jpg>

At this screen I hit the 'a' key. This brings up a prompt to name my secret, with the prefix of the path already set:

<img src=images/add_secret_b.jpg>

If I want to back out and cancel this I can leave the name blank and just hit the enter key, otherwise finish the path by typing in the name of my new secret, new_secret. (You can of course choose any name so long as it is not already in use at that path) The path to the local directory is burned in to help prevent any mistakes and only accepts the name of the new secret. I hit enter and am taken to the edit screen.

<img src=images/add_secret_c.jpg>

At this point you will notice the full path and secret name are pre-filled on the screen. This provides one last validation for you to double-check this is correct. Confirm that this looks correct and if so, right-arrow to the end of that line and use your delete key to remove it. Now you can enter valid json or in my case I will paste a new json body into this screen using ctrl-v. As mentioned above in edit mode if your JSON is invalid an error will be thrown and you can retry.

<img src=images/add_secret_d.jpg>

I hit ctrl-x to save and write my changes to Vault. Once done I browse back to secret/davetest/dev-gke and see my new secret:

<img src=images/add_secret_e.jpg>

And, if I select new_secret to view it:

<img src=images/add_secret_f.jpg>

### Delete a Secret

See the section above on Writing or Exporting a Secret prior to using the Delete option. You may first wish to export or back up the secret locally just in case you need to restore it.

As with the option to add a secret you first must navigate down the path to the secret which you intend to delete. This will set the path prefix for you and help avoid mistakes. Once there strike your 'd' key for delete and append the name of the secret you wish to delete to the prefixed path. Press enter and you will be asked to confirm. If you type 'n' you will be returned to the top level listing. Typing 'y' will proceed to delete the secret.

<img src=images/delete.jpg>

Vault clients typically only delete the last mile of any path, that is the secret. To delete a path you must work your way back the path deleting.

## Rollback Secret

For mounts that are using KVv2 you can roll back a secret that has been edited but not deleted. Using browse mode navigate to that secret in question. In view mode hit the 'r' key to roll back. You will be asked to confirm this. Type 'y' to roll back or 'n' to exit. If you select 'y' the secret will be reverted to the last version. If you want to re-revert you can also do this by viewing that same secret and hitting the 'r' key and repeating. Each time you roll back you increment the version number.

<img src=images/rollback.jpg>

## Display Token Info

From just about any screen hit the 't' key to display your token metadata. This has helpful debugging info but also contains info about when your token was issued, to whom it was issued, when it expires, which group you are a member of etc..

<img src=images/token.jpg>

### Run As SuperUser Option

If you are in the Vault Super User group and want to run Vault-Tui as a super user you can select that option from the initial run time configuration menu. You will then be prompted to log in with your super user account like so:

<img src=images/superuser.jpg>

Once logged in you will notice in the header your role is reflected as superuser.

<img src=images/superuser_header.jpg>

If running as superuser different footer options may appear. For example if you are a superuser you will see a Policies=p option in the footer. Hitting your 'p' key will bring up the Vault policies listing. This listing will not be viewable to normal users. Notice in this screenshot we see a policies option in the footer and our role in the header is super-user. Note this is dependent upon how your authentication backend is configured. Mine supports OKTA so I have this enabled.

### Show Vault Policy Groups

With your superuser role you can hit the 'p' key to display the current policy groups as we see in the next screenshot. Scroll that list and select a group to display the current configuration.  A scrollable display will appear listing the current policy. Once done hit your left arrow key to return to the main menu.

<img src=images/policy_list.jpg>