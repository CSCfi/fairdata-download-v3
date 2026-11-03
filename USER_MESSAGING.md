<!-- markdownlint-disable MD041 -->

The following are proposed snippets of user messaging which can be included in notifications, change notes, online documentation, or in other user-facing communication channels, which explain the most significant changes to the Fairdata Download Service and Dataset Metrics and Reporting introduced on conjunction with v3 of the Download Service.

----

The new version of the Fairdata Download Service introduces more dynamic, scalable, and resource efficient methods for accessing dataset content, based on WebDAV, which provide immediate access to all available datasets of any size without the need to first request the generation of download packages and wait for generation to complete. 

The new Download Service supports mounting datasets read-only in your local filesystem, alleviating the need to first download the dataset before accessing the dataset content, as well as using tools such as rclone for efficient download and easy resumption of interupted downloads. Because these new access methods do not correspond to traditional download of monolithic zip packages, and are highly flexible and dynamic, the nature of user consumption of dataset content via the Download Service has become much more varied and complex to track. Consequently, total zip downloads will no longer be as informative regarding user access and engagement with the dataset content, and for larger datasets, zip download will seldom if ever be used.

As a result of these changes, we have refined the metrics gathered and reported pertaining to dataset access and consumption, such that the key metric reported to reflect the level of user engagement with dataset content is the total number of days during which one or more users accessed the dataset content at some time during that day. This new metric is fully compatible with all Download Service events recorded to date, for all versions of the Download Service, and the online reports have been updated to provide this new metric for all datasets for all periods since metrics have been collected by any version of the Download Service.

Other metrics such as complete zip downloads, partial zip downloads, and individual file downloads, successful or failed, are still collected insofar as those events occur, and those metrics are available in the raw JSON and CSV reports associated with the online HTML reports; however, those metrics are considered internal technical metrics for use by Fairdata, and their proper interpretation requires knowledge of the nature and behavior of the Fairdata services; therefore they are no longer presented nor promoted to end users in the online reports.

The changes to metrics reporting only concern dataset content access. Metrics pertaining to views in Etsin remain unchanged.
