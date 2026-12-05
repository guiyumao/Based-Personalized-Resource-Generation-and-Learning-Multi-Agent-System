"""Use a fresh isolated RabbitMQ queue and restart the broker between stages."""
import json
import sys

import pika

from common.config import get_settings
from common.messaging.rabbitmq import RabbitMQPublisher


queue = "release_rehearsal_persistence"
message = {"source": "release_rehearsal", "persistent": True}
stage = sys.argv[1]
if stage == "publish":
    RabbitMQPublisher().publish(queue, message)

with pika.BlockingConnection(pika.URLParameters(get_settings().rabbitmq_url)) as connection:
    channel = connection.channel()
    method, properties, body = channel.basic_get(queue, auto_ack=False)
    assert method is not None and json.loads(body) == message
    assert properties.delivery_mode == 2
    if stage == "publish":
        channel.basic_nack(method.delivery_tag, requeue=True)
        redelivery, _, repeated_body = channel.basic_get(queue, auto_ack=False)
        assert redelivery is not None and redelivery.redelivered and repeated_body == body
        channel.basic_nack(redelivery.delivery_tag, requeue=True)
        print("PASS application publish, explicit NACK and broker redelivery", flush=True)
    elif stage == "consume":
        channel.basic_ack(method.delivery_tag)
        assert channel.basic_get(queue, auto_ack=False)[0] is None
        channel.queue_delete(queue, if_unused=True, if_empty=True)
        print("PASS persistent message survived broker restart; ACK emptied the queue", flush=True)
    else:
        raise SystemExit("Expected publish or consume")
