from copy import copy
from multiprocessing import Array, Queue

from game.rlearning.utils.model import get_class_by_name


class RequestRouter:
    def __init__(self, queues, routes):
        self.queues = queues
        self.routes = routes

    def put(self, request):
        service = 0 if request.policy_id == "main" else self.routes[request.worker_id]
        self.queues[service].put(request)


class InferenceCommunication:
    def __init__(self, num_worker, input_packing=None, num_services=1):
        self.request_queues = [Queue() for _ in range(num_services)]
        self.control_queues = [Queue() for _ in range(num_services)]
        self.response_queues = [Queue() for _ in range(num_worker)]
        self.routes = Array("i", num_worker, lock=False)

        self.request_queue = self.request_queues[0] if num_services == 1 else RequestRouter(self.request_queues, self.routes)
        self.control_queue = self.control_queues[0]
        self.state_packer = None

        settings = input_packing or {}
        if settings.get("enabled", False):
            self.state_packer = get_class_by_name(settings["class_name"])()

    def for_server(self, service_id):
        connection = copy(self)
        connection.service_id = service_id
        connection.request_queue = self.request_queues[service_id]
        connection.control_queue = self.control_queues[service_id]
        return connection

    def pack_state(self, state, config_path):
        return state if self.state_packer is None else self.state_packer(state, config_path)