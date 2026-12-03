#!/bin/sh
set -eu

for topic in \
  metrics.click \
  metrics.page_view \
  metrics.quality_change \
  metrics.video_completed \
  metrics.search_filter \
  metrics.dead_letter
do
  /opt/kafka/bin/kafka-topics.sh \
    --bootstrap-server kafka:9092 \
    --create --if-not-exists \
    --topic "$topic" \
    --partitions 3 \
    --replication-factor 1
done
