import Stats from "./Stats";
import Table from "./Table";

export default function Dashboard({ invoices, onOpen }) {
    return (
        <>
            <Stats invoices={invoices} />
            <Table invoices={invoices} onOpen={onOpen} />
        </>
    );
}