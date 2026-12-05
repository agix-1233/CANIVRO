# Administration and backups

Open **Administration** from the workspace header. Windows asks for administrator approval. In initial setup, operators can continue with the shortcuts they already use.

## Assign staff access

1. In **Staff access**, choose the existing Stock and Accounts shortcuts for this workstation. Place the managed shortcuts somewhere only authorized administrators can edit.
2. Enter the operator’s existing Windows account as `COMPUTER\user` or `DOMAIN\user`, choose **Stock**, **Accounts** or **Both**, and select **Add or update**. For a local account you can also enter its username.
3. Turn on **Require a workspace role** and select **Save staff access**. Switch the workspace session to the operator’s Windows account for the test. Confirm they can see and open the correct modules.
4. To pause role enforcement, clear **Require a workspace role** and save.

Roles are per workstation and apply to the Canivro launcher. Windows share permissions and the existing Access protections govern access to customer, stock and accounting data. Windows administrators manage staff assignments. The launcher uses existing Windows identities and stores no staff passwords.

## Schedule verified copies of the data

1. On the main computer, open **Administration → Backups** from the Windows profile that will run the task.
2. Select the actual shared back-end `.mdb` or `.accdb`. Add any separate data files the business has confirmed it relies on, such as an active year-end data file. Pick a backup folder apart from the source folder and accessible to the backup operator.
3. Pick a daily time when staff usually close Access, then select **Save daily schedule**. The computer and backup destination must be available. Keep that Windows profile signed in at backup time. The workstation can be locked.
4. Close Access on all test workstations, then choose **Back up now**. Verify the last attempt and archive shown in Administration. Each ZIP has the copied files and a SHA-256 manifest. The app checks the copies before it lists the archive as complete. If a database stays open, Windows retries the task every 15 minutes up to eight times after a failed scheduled run.
5. Keep the working Access backup process in place through the trial. Agree on storage capacity and retention with the backup owner. The new task keeps earlier ZIPs and has a **Pause daily schedule** control.

The task belongs to the Windows profile that installed it. Move or replace the executable only after updating the task to point to its new location. Review the last completed time through **Backups** and check the task history in Windows Task Scheduler after the first scheduled night.

## Test a restore

Choose the latest verified ZIP, extract its numbered database folders into a separate test folder, and confirm that opening the test modules can only reach those restored files. Check stock quantities, a recent invoice, the corresponding account totals and any separate files chosen for the backup. Use the test results to decide whether the backup meets the business’s recovery needs. [Microsoft Access backup and restore](https://support.microsoft.com/en-us/access/protect-your-data-with-backup-and-restore-processes)
