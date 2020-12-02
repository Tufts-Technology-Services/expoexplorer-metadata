---
ExpoExplorer
---

combine poster metadata entry form with search and display.

//TODO: convert all pngs to webp. migrate from ImageMagick to GraphicsMagick. the app will be much faster.

//TODO: backend app: make sure gzip is enabled in apache, separate static resources from java backend (wait for React rewrite?)

//TODO: update dependencies, at least to latest Django 2.x version. update postgresql?

//TODO: ajax request for thumbnail of pdf.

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


