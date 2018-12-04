---
ExpoExplorer
---

combine poster metadata entry form with search and display.

//TODO: ajax request for thumbnail of pdf.
//TODO: generate thumbnails on save signal ... can I check if the file changed?
//TODO: image management
//TODO: index to solr on save signal. check last_modified for all objects?
//TODO: serve banana code from this app
//TODO: images to S: drive?


backup poster data:
```
 manage.py dumpdata posterform --exclude posterform.course --exclude posterform.coursecode --exclude posterform.method --exclude posterform.topic --exclude posterform.subtopic --exclude posterform.department --exclude posterform.school --exclude posterform.degree --exclude posterform.geonameid > posterdb_2018_12_4.json
 ```
 
 backup groups:
 ```
  manage.py dumpdata auth --exclude auth.user --exclude auth.group_permissions --exclude auth.permission --exclude auth.user_groups > auth_setup.json
  ```
  backup authorized users:
  ```

```


