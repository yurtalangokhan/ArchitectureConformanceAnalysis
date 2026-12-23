import java.net.URL;

class Interaction {
    void examples() throws Exception {
        ServiceLoadBalancer.loadBalanceRESTOperation(Service.CATALOG, "list", Object.class, handler);
        LoadBalancedCRUDOperations.getEntity(Service.INVENTORY, "items", Item.class, id);
        URL url = new URL("http://orders:8080/status");
        url.openConnection();

        // These are not calls to identified HTTP services.
        ServiceLoadBalancer.preInitializeServiceLoadBalancers(Service.STOCK);
        new URL("https://unused:8080/");
        new URL("file:///tmp/file").openConnection();
        other.getEntity(Service.PRICING, "read");
    }
}
